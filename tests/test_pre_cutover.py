"""Safe closure must be proved from full evidence and fresh current-runtime checks."""

import json
import os
import socket
from pathlib import Path
from string import Template
from types import SimpleNamespace

import pytest
from test_managed import APP, install, recipe
from test_managed import managed as managed

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.wire import digest, dumps, loads
from flamoris_updater_adapters.diagnostics import Log, effect, recording
from flamoris_updater_adapters.journal import Journal, exclusive
from flamoris_updater_adapters.managed import MANAGED_TOOLS, Recipe, Start
from flamoris_updater_adapters.pre_cutover import RecoveryCheck, RecoveryClose, recover

JOB = "job-" + "c" * 32
OLD = "job-" + "b" * 32


@pytest.fixture
def failed(tmp_path):
    state = tmp_path / "manager"
    journal = Journal(state)
    candidate = Recipe.model_validate(recipe("1.1.0"))
    profile = json.loads(
        Template(json.dumps(recipe()["application"])).substitute(
            root=str(tmp_path / "apps"), package=str(tmp_path / "inputs")
        )
    )
    profile["files"][0]["source"]["digest"] = digest(b"env")
    current = {
        "application_id": APP,
        "release": "1.0.0",
        "phase": "succeeded",
        "job_id": OLD,
        "profile": profile,
        "previous": None,
        "older": [],
    }
    job = {
        "job_id": JOB,
        "application_id": APP,
        "action": "update",
        "release": "1.1.0",
        "from_release": "1.0.0",
        "host": socket.gethostname(),
        "platform": "linux/amd64",
        "recipe": digest(dumps(candidate)),
        "created_at": 1,
        "phase": "recovery_required",
        "step": "download",
        "error": "invalid_profile",
        "failure": {"error": "invalid_profile", "kind": "operation_error"},
    }
    with journal.transaction() as db:
        journal.put("managed_job", JOB, job, db)
        journal.put("managed_app", APP, current, db)
        journal.put("managed_recipe", JOB, candidate.model_dump(), db)
        journal.put("managed_request", "original-key", {"job_id": JOB}, db)
    with recording(journal, JOB) as log:
        log.append(
            "job.accepted",
            "recorded",
            {
                k: job[k]
                for k in (
                    "application_id",
                    "action",
                    "release",
                    "from_release",
                    "recipe",
                    "host",
                    "platform",
                    "created_at",
                )
            },
        )
        log.append("job.state", "intent", {"step": "download", "error": None})

        def broken():
            raise UpdateError("invalid_profile")

        with pytest.raises(UpdateError):
            effect("download", lambda: effect("configuration.generate", broken))
        log.append(
            "job.state", "recovery_required", {"step": "download", "error": "invalid_profile"}
        )
    observed = {
        "Id": "retained-container",
        "Image": profile["image_id"],
        "State": {"Running": True},
    }
    calls = []
    fault = {"health": False, "runtime": False, "callback": None}

    def verify(app):
        calls.append("verify")
        if fault["runtime"]:
            raise UpdateError("outcome_unknown")

    def health(app):
        calls.append("health")
        if fault["callback"]:
            fault["callback"]()
        if fault["health"]:
            raise UpdateError("outcome_unknown")

    def command(argv):
        assert argv[:3] == ["/usr/bin/docker", "container", "inspect"]
        calls.append("inspect")
        return dumps(observed)

    manager = SimpleNamespace(
        state=state,
        journal=journal,
        hardware=lambda: "linux/amd64",
        installer=lambda cfg: SimpleNamespace(
            _verify_running=verify, health=health, command=command
        ),
    )
    return SimpleNamespace(
        manager=manager,
        calls=calls,
        observed=observed,
        fault=fault,
        args=RecoveryCheck(application_id=APP, job_id=JOB),
    )


def close_args(e, checked):
    return RecoveryClose(**e.args.model_dump(), verification_digest=checked["verification_digest"])


def test_check_is_readonly_close_is_atomic_and_lost_reply_is_idempotent(failed):
    e = failed
    journal = e.manager.journal
    before = journal.get("managed_job", JOB)
    current = journal.get("managed_app", APP)
    logs = Log(journal, JOB).page(0, 50)
    checked = recover(e.manager, e.args)
    assert checked["phase"] == "verified_pre_cutover" and not checked["applied"]
    assert journal.get("managed_job", JOB) == before
    assert journal.get("managed_app", APP) == current
    assert Log(journal, JOB).page(0, 50) == logs
    result = recover(e.manager, close_args(e, checked), close=True)
    terminal = journal.get("managed_job", JOB)
    assert terminal["phase"] == "failed_safe"
    assert terminal["error"] == before["error"] and terminal["failure"] == before["failure"]
    assert terminal["step"] == "download"
    assert journal.get("managed_app", APP) == current
    assert journal.get("managed_request", "original-key")["job_id"] == JOB
    assert Log(journal, JOB).page(0, 50) == logs
    count = len(e.calls)
    assert recover(e.manager, close_args(e, checked), close=True) == result
    assert len(e.calls) == count
    assert e.calls == ["verify", "health", "inspect"] * 2


@pytest.mark.parametrize(
    "fault",
    [
        "no_logs",
        "missing_row",
        "sequence",
        "head",
        "no_acceptance",
        "binding",
        "hidden_stop",
        "unknown_operation",
        "migration",
        "incomplete_last",
        "wrong_app",
        "wrong_host",
        "wrong_cpu",
        "not_update",
        "active",
        "after_stop",
        "retained",
        "wrong_current",
        "unhealthy",
        "runtime_drift",
        "other_blocker",
        "native",
        "recipe_changed",
        "no_recipe",
        "image_changed",
        "not_running",
    ],
)
def test_uncertainty_or_any_cutover_evidence_keeps_blocker(failed, fault):
    e = failed
    journal = e.manager.journal
    with journal.transaction() as db:
        job = journal.get("managed_job", JOB, db)
        current = journal.get("managed_app", APP, db)
        if fault == "no_logs":
            db.execute("DELETE FROM records WHERE kind='managed_log'")
        elif fault == "missing_row":
            db.execute(
                "DELETE FROM records WHERE kind='managed_log' AND id=?", (JOB + ":00000003",)
            )
        elif fault == "head":
            journal.put("managed_log_head", JOB, {"sequence": 999}, db)
        elif fault in {
            "sequence",
            "no_acceptance",
            "binding",
            "hidden_stop",
            "unknown_operation",
            "migration",
            "incomplete_last",
        }:
            seq = 1 if fault in {"no_acceptance", "binding"} else 3
            if fault == "incomplete_last":
                seq = journal.get("managed_log_head", JOB, db)["sequence"]
            key = f"{JOB}:{seq:08d}"
            entry = journal.get("managed_log", key, db)
            if fault == "sequence":
                entry["sequence"] = 99
            elif fault == "binding":
                entry["details"]["recipe"] = digest(b"another")
            elif fault == "incomplete_last":
                entry["outcome"] = "running"
            else:
                entry["operation"] = {
                    "no_acceptance": "layout.candidate",
                    "hidden_stop": "stop",
                    "unknown_operation": "future.effect",
                    "migration": "app_database_migrate",
                }[fault]
                entry["step"] = entry["operation"]
            journal.put("managed_log", key, entry, db)
        elif fault == "wrong_app":
            e.args = RecoveryCheck(application_id="other-app", job_id=JOB)
        elif fault == "wrong_host":
            job["host"] = "another-host"
        elif fault == "wrong_cpu":
            job["platform"] = "linux/arm64"
        elif fault == "not_update":
            job["action"] = "install"
        elif fault == "active":
            job["phase"] = "running"
        elif fault == "after_stop":
            job["step"] = "stop"
        elif fault == "retained":
            job["retained_candidate"] = {"container": "old"}
        elif fault == "wrong_current":
            current["release"] = "1.1.0"
        elif fault == "unhealthy":
            e.fault["health"] = True
        elif fault == "runtime_drift":
            e.fault["runtime"] = True
        elif fault == "other_blocker":
            journal.put("managed_job", OLD, {"phase": "intent", "action": "self_update"}, db)
        elif fault == "native":
            current["profile"]["kind"] = "native"
        elif fault == "recipe_changed":
            raw = journal.get("managed_recipe", JOB, db)
            raw["generated"]["runtime.env"] += "CHANGED=1\n"
            journal.put("managed_recipe", JOB, raw, db)
        elif fault == "no_recipe":
            db.execute("DELETE FROM records WHERE kind='managed_recipe'")
        elif fault == "image_changed":
            e.observed["Image"] = digest(b"unexpected")
        elif fault == "not_running":
            e.observed["State"]["Running"] = False
        journal.put("managed_job", JOB, job, db)
        journal.put("managed_app", APP, current, db)
    before = journal.get("managed_job", JOB)
    with pytest.raises(UpdateError):
        recover(e.manager, e.args)
    assert journal.get("managed_job", JOB) == before
    assert journal.get("managed_pre_cutover", JOB) is None


@pytest.mark.parametrize("change", ["job", "installation", "runtime", "health"])
def test_apply_rechecks_changes_after_readonly_check(failed, change):
    e = failed
    checked = recover(e.manager, e.args)
    if change in {"job", "installation"}:
        kind, key = ("managed_job", JOB) if change == "job" else ("managed_app", APP)
        with e.manager.journal.transaction() as db:
            record = e.manager.journal.get(kind, key, db)
            record["new_revision_marker"] = True
            e.manager.journal.put(kind, key, record, db)
    elif change == "runtime":
        e.observed["Id"] = "a-replacement-container"
    else:
        e.fault["health"] = True
    with pytest.raises(UpdateError):
        recover(e.manager, close_args(e, checked), close=True)
    assert e.manager.journal.get("managed_job", JOB)["phase"] == "recovery_required"


def test_recovery_obeys_worker_lock_and_detects_state_change_during_probe(failed):
    e = failed
    with exclusive(e.manager.state / "manager.lock"), pytest.raises(UpdateError) as error:
        recover(e.manager, e.args)
    assert error.value.code == "busy"
    checked = recover(e.manager, e.args)

    def change():
        with e.manager.journal.transaction() as db:
            current = e.manager.journal.get("managed_app", APP, db)
            current["external_change"] = True
            e.manager.journal.put("managed_app", APP, current, db)

    e.fault["callback"] = change
    with pytest.raises(UpdateError):
        recover(e.manager, close_args(e, checked), close=True)
    assert e.manager.journal.get("managed_job", JOB)["phase"] == "recovery_required"


def test_commit_survives_export_failure_and_retry_returns_original_receipt(failed, monkeypatch):
    e = failed
    checked = recover(e.manager, e.args)
    original = e.manager.journal.flush_export

    def broken():
        raise OSError(28, "private detail")

    monkeypatch.setattr(e.manager.journal, "flush_export", broken)
    with pytest.raises(OSError):
        recover(e.manager, close_args(e, checked), close=True)
    assert e.manager.journal.get("managed_job", JOB)["phase"] == "failed_safe"
    monkeypatch.setattr(e.manager.journal, "flush_export", original)
    assert recover(e.manager, close_args(e, checked), close=True)["phase"] == "failed_safe"


def test_new_tools_keep_read_check_and_mutating_close_distinct():
    assert MANAGED_TOOLS["updater_update_recovery_check"][2] == "read"
    assert MANAGED_TOOLS["updater_update_recovery_close"][2] == "execute"


@pytest.mark.skipif(os.geteuid() != 0, reason="Real protected manager flow runs in root CI")
@pytest.mark.parametrize("stopping_point", ["configuration", "stage"])
def test_real_failed_configuration_can_close_without_reconstructing_candidate(
    managed, stopping_point
):
    e = managed
    if stopping_point == "configuration":
        e.catalog["recipes"][-1]["generated"]["runtime.env"] += "NEW=$NEW_REQUIRED_SETTING\n"
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    # Publish a new immutable recipe whose new setting is absent from installed
    # values. _profile fails before verifying/stopping the old runtime.
    args = Start(application_id=APP, release="1.3.0", request_key="broken-update")
    job = e.manager.start("update", args)
    factory = e.manager.installer
    if stopping_point == "stage":

        def failed_stage(cfg):
            instance = factory(cfg)

            def fail(app):
                raise UpdateError("outcome_unknown")

            instance._stage = fail
            return instance

        e.manager.installer = failed_stage
    e.manager.run_job(job["job_id"])
    e.manager.installer = factory
    before = e.manager.journal.get("managed_app", APP)
    candidate = e.manager.state / "packages" / job["job_id"] / "image.tar"
    assert candidate.read_bytes() == b"image"
    env = Path(before["profile"]["environment_file"])
    env_bytes = env.read_bytes()
    e.calls.clear()
    request = {"application_id": APP, "job_id": job["job_id"]}
    checked = e.manager.invoke("updater_update_recovery_check", request)
    e.manager.invoke(
        "updater_update_recovery_close",
        {**request, "verification_digest": checked["verification_digest"]},
    )
    assert e.manager.journal.get("managed_app", APP) == before
    assert candidate.read_bytes() == b"image" and env.read_bytes() == env_bytes
    assert all(c[:3] == ["/usr/bin/docker", "container", "inspect"] for c in e.calls)
    assert e.manager.start("update", args)["phase"] == "failed_safe"
    assert (
        e.manager.start("update", args.model_copy(update={"request_key": "new-attempt"}))["phase"]
        == "accepted"
    )


@pytest.mark.parametrize("state", ["active", "activating", "failed", "missing", "nonroot"])
def test_offline_command_requires_root_and_every_service_inactive(monkeypatch, state, capsys):
    from flamoris_updater_adapters import pre_cutover_cli as cli

    monkeypatch.setattr(cli.os, "geteuid", lambda: 1000 if state == "nonroot" else 0)
    calls = []

    def command(argv):
        calls.append(argv)
        assert argv[:2] == ["/usr/bin/systemctl", "show"]
        assert argv[2] in cli.UNITS
        return (
            (b"not-found" if state == "missing" else b"loaded")
            if "--property=LoadState" in argv
            else state.encode()
        )

    monkeypatch.setattr(cli, "run", command)
    monkeypatch.setattr(
        cli, "Manager", lambda *_args, **_kwargs: pytest.fail("must not open journals")
    )
    with pytest.raises(SystemExit) as error:
        cli.main(["--setup", "/never-read", "--application", APP, "--job", JOB])
    assert error.value.code == 1
    assert '"error"' in capsys.readouterr().err
    if state == "nonroot":
        assert not calls


@pytest.mark.skipif(os.geteuid() != 0, reason="Real root-owned setup checks run in root CI")
@pytest.mark.parametrize("mode", [0o644, 0o640, 0o600, 0o666, "symlink"])
def test_offline_bootstrap_setup_matches_real_public_readable_contract(
    failed, tmp_path, monkeypatch, capsys, mode
):
    from flamoris_updater_adapters import pre_cutover_cli as cli
    from flamoris_updater_adapters.setup import BootstrapConfig

    cfg = BootstrapConfig(
        state_directory=str(tmp_path / "web"),
        helper_state_directory=str(failed.manager.state),
        root=str(tmp_path / "apps"),
        socket_path=str(tmp_path / "ipc/manager.sock"),
        service_uid=10001,
        service_gid=10001,
        public_origin="http://127.0.0.1:8764",
    )
    setup = tmp_path / "setup.json"
    raw = dumps(cfg)
    setup.write_bytes(raw)
    setup.chmod(0o644 if mode == "symlink" else mode)
    selected = setup
    if mode == "symlink":
        selected = tmp_path / "linked-setup.json"
        selected.symlink_to(setup)
    calls, managers = [], []

    def command(argv):
        calls.append(argv)
        assert argv[:2] == ["/usr/bin/systemctl", "show"]
        return b"loaded" if "--property=LoadState" in argv else b"inactive"

    def factory(state, root, *, self_configuration):
        assert state == cfg.helper_state_directory and root == cfg.root
        assert self_configuration == cfg
        managers.append(state)
        return failed.manager

    monkeypatch.setattr(cli, "run", command)
    monkeypatch.setattr(cli, "Manager", factory)
    arguments = ["--setup", str(selected), "--application", APP, "--job", JOB]
    if mode in {0o666, "symlink"}:
        with pytest.raises(SystemExit):
            cli.main(arguments)
        assert not managers
        assert '"unsafe_storage"' in capsys.readouterr().err
    else:
        cli.main(arguments)
        assert loads(capsys.readouterr().out.encode())["phase"] == "verified_pre_cutover"
        assert managers
    assert len(calls) == 6
    assert setup.read_bytes() == raw
    assert setup.stat().st_mode & 0o777 == (0o644 if mode == "symlink" else mode)
    assert failed.manager.journal.get("managed_job", JOB)["phase"] == "recovery_required"
