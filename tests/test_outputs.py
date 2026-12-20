"""Known media binding configuration uses the managed Job path and real storage."""

import copy
import os
from pathlib import Path

import httpx
import pytest
from test_managed import APP, install
from test_managed import managed as managed_fixture

from flamoris_update_core.errors import UpdateError
from flamoris_updater_adapters.outputs import check_directory, directory_syntax

managed = managed_fixture

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason="Root filesystem CI")


def setup(e, monkeypatch, controller="1.0.1"):
    for recipe in e.catalog["recipes"]:
        recipe["application"]["mounts"][0]["target"] = "/data/private"
        recipe["application"]["components"] = {"flamoris-generation-controller": controller}
    e.manager.configure("https://releases.example.invalid/catalog.json")
    installed = install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    env = Path(e.manager.journal.get("managed_app", APP)["profile"]["environment_file"])
    env.write_bytes(env.read_bytes() + b"FLAMORIS_CONTROLLER_TOKEN=" + b"a" * 32 + b"\n")
    monkeypatch.setattr("flamoris_updater_adapters.outputs.writable_by_runtime", lambda _: True)
    media = e.tmp / "media"
    media.mkdir(mode=0o2755)
    (media / "existing.wav").write_bytes(b"keep-existing")
    return installed, media, env


def configure(e, directory, key="output-choice"):
    return e.manager.invoke(
        "updater_outputs_configure",
        {"application_id": APP, "request_key": key, "directories": {"yue2": str(directory)}},
    )


def test_configuration_survives_manager_restart_and_release_update(managed, monkeypatch):
    e = managed
    package, media, env = setup(e, monkeypatch)
    before = env.read_bytes()
    metadata = media.stat()
    job = configure(e, media)
    assert configure(e, media)["job_id"] == job["job_id"]
    with pytest.raises(UpdateError) as err:
        configure(e, "", key="output-choice")
    assert err.value.code == "idempotency_conflict"
    calls = len(e.calls)
    e.manager.run_job(job["job_id"])
    assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "succeeded"
    assert not any(c[1] == "load" for c in e.calls[calls:])
    current = e.manager.journal.get("managed_app", APP)
    assert current["job_id"] == package["job_id"]
    assert current["configuration_job_id"] == job["job_id"]
    assert current["profile"]["output_directories"] == {"yue2": str(media)}
    run = next(c for c in e.calls[calls:] if c[1] == "run")
    assert "type=bind,src=" + str(media) + ",dst=/data/music-output" in run
    assert "FLAMORIS_YUE2_OUTPUT_ROOT=/data/music-output" in run
    assert env.read_bytes() == before
    assert (media / "existing.wav").read_bytes() == b"keep-existing"
    assert (media.stat().st_mode, media.stat().st_uid, media.stat().st_gid) == (
        metadata.st_mode,
        metadata.st_uid,
        metadata.st_gid,
    )
    from flamoris_updater_adapters.managed import Manager, Start

    e.manager = Manager(
        e.manager.state, e.manager.root, installer=e.manager.installer, client=e.manager.client
    )
    upgrade = e.manager.start(
        "update", Start(application_id=APP, release="1.1.0", request_key="next-version")
    )
    e.manager.run_job(upgrade["job_id"])
    outcome = e.manager.journal.get("managed_job", upgrade["job_id"])
    assert outcome["phase"] == "succeeded", {
        k: outcome.get(k) for k in ("phase", "step", "error", "failure")
    }
    assert e.manager.journal.get("managed_app", APP)["profile"]["output_directories"] == {
        "yue2": str(media)
    }
    assert media.exists() and (media / "existing.wav").read_bytes() == b"keep-existing"
    assert env.read_bytes() == before


def test_disable_and_previous_cleanup_keep_media_and_current_package(managed, monkeypatch):
    e = managed
    package, media, _ = setup(e, monkeypatch)
    first = configure(e, media)
    e.manager.run_job(first["job_id"])
    job = configure(e, "", key="disable-output")
    e.manager.run_job(job["job_id"])
    assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "succeeded"
    assert any("FLAMORIS_YUE2_OUTPUT_ROOT=" in c for c in e.calls if c[1] == "run")
    e.manager.delete_previous(APP)
    assert (e.manager.state / "packages" / package["job_id"]).exists()
    assert (media / "existing.wav").read_bytes() == b"keep-existing"


@pytest.mark.parametrize("bad", ["missing", "symlink", "state", "app", "permission"])
def test_invalid_media_directory_has_no_container_effect(managed, monkeypatch, bad):
    e = managed
    _, media, _ = setup(e, monkeypatch)
    if bad == "missing":
        media = e.tmp / "absent"
    elif bad == "symlink":
        alias = e.tmp / "alias"
        alias.symlink_to(media, target_is_directory=True)
        media = alias
    elif bad == "state":
        media = e.manager.state
    elif bad == "app":
        media = e.manager.root / APP / "data"
    else:
        monkeypatch.setattr(
            "flamoris_updater_adapters.outputs.writable_by_runtime", lambda _: False
        )
    calls = len(e.calls)
    with pytest.raises(UpdateError):
        configure(e, media)
    assert len(e.calls) == calls


@pytest.mark.parametrize("failure", ["busy", "health"])
def test_execution_failure_keeps_old_binding_and_records_no_replay(managed, monkeypatch, failure):
    e = managed
    _, media, _ = setup(e, monkeypatch)
    before = copy.deepcopy(e.manager.journal.get("managed_app", APP)["profile"])
    job = configure(e, media)
    e.fail[failure] = True
    calls = len(e.calls)
    e.manager.run_job(job["job_id"])
    failed = e.manager.journal.get("managed_job", job["job_id"])
    assert failed["phase"] == "recovery_required"
    assert e.manager.journal.get("managed_app", APP)["profile"] == before
    if failure == "busy":
        assert not any(c[1] == "stop" for c in e.calls[calls:])
    else:
        assert "retained_candidate" in failed
    calls = len(e.calls)
    e.manager.run_job(job["job_id"])
    assert len(e.calls) == calls


def test_changed_profile_between_admission_and_execution_stops(managed, monkeypatch):
    e = managed
    _, media, _ = setup(e, monkeypatch)
    job = configure(e, media)
    installed = e.manager.journal.get("managed_app", APP)
    installed["profile"]["health_timeout_seconds"] = 12
    e.manager.persist("managed_app", APP, installed)
    calls = len(e.calls)
    e.manager.run_job(job["job_id"])
    assert e.manager.journal.get("managed_job", job["job_id"])["error"] == "operation_conflict"
    assert len(e.calls) == calls


@pytest.mark.parametrize(
    "source",
    [
        "/",
        "/srv",
        "/etc/secrets",
        "/run/docker",
        "/data/../private",
        "relative/path",
        "/data/media,readonly",
        "/data/media\nnext",
    ],
)
def test_reject_unsafe_directory_syntax(source):
    with pytest.raises(ValueError):
        directory_syntax(source)


def test_runtime_permission_check_observes_uid_and_parent_traversal(tmp_path):
    for parent in [tmp_path, *tmp_path.parents]:
        if parent == Path("/tmp"):
            break
        os.chmod(parent, 0o755)
    media = tmp_path / "public"
    media.mkdir(mode=0o700)
    with pytest.raises(UpdateError):
        check_directory(str(media), [])
    os.chown(media, 10001, 10001)
    check_directory(str(media), [])
    os.chmod(tmp_path, 0o700)
    with pytest.raises(UpdateError):
        check_directory(str(media), [])


def test_idle_http_has_bounded_body_and_no_redirect(managed, monkeypatch):
    from flamoris_updater_adapters.install import DockerApplication
    from flamoris_updater_adapters.outputs import idle

    e = managed
    setup(e, monkeypatch)
    app = DockerApplication.model_validate(e.manager.journal.get("managed_app", APP)["profile"])
    e.manager.client = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"x" * 262145))
    )
    with pytest.raises(UpdateError):
        idle(e.manager, app)


def test_shared_input_retains_media_settings_across_update(managed, monkeypatch):
    from flamoris_updater_adapters.managed import Manager, Start

    e = managed
    _, media, env = setup(e, monkeypatch, controller="1.0.3")
    reference = e.tmp / "comfy-input"
    reference.mkdir()
    (reference / "original.png").write_bytes(b"original")
    before = env.read_bytes()
    job = e.manager.invoke(
        "updater_outputs_configure",
        {
            "application_id": APP,
            "request_key": "shared-reference",
            "directories": {"comfyui": str(reference), "yue2": str(media)},
        },
    )
    e.manager.run_job(job["job_id"])
    outcome = e.manager.journal.get("managed_job", job["job_id"])
    assert outcome["phase"] == "succeeded", outcome.get("error")
    current = e.manager.journal.get("managed_app", APP)["profile"]
    assert current["input_directories"] == {"comfyui": str(reference)}
    assert current["output_directories"] == {"yue2": str(media)}
    assert any("FLAMORIS_COMFYUI_INPUT_ROOT=/data/comfyui-input" in c for c in e.calls)
    e.manager = Manager(
        e.manager.state, e.manager.root, installer=e.manager.installer, client=e.manager.client
    )
    upgrade = e.manager.start(
        "update", Start(application_id=APP, release="1.1.0", request_key="reference-update")
    )
    e.manager.run_job(upgrade["job_id"])
    assert e.manager.journal.get("managed_job", upgrade["job_id"])["phase"] == "succeeded"
    assert e.manager.journal.get("managed_app", APP)["profile"]["input_directories"] == {
        "comfyui": str(reference)
    }
    disabled = e.manager.invoke(
        "updater_outputs_configure",
        {
            "application_id": APP,
            "request_key": "disable-reference",
            "directories": {"comfyui": ""},
        },
    )
    e.manager.run_job(disabled["job_id"])
    assert e.manager.journal.get("managed_job", disabled["job_id"])["phase"] == "succeeded"
    assert e.manager.journal.get("managed_app", APP)["profile"]["output_directories"] == {
        "yue2": str(media)
    }
    assert (reference / "original.png").read_bytes() == b"original"
    assert env.read_bytes() == before


@pytest.mark.parametrize("controller", ["1.0.1", "1.0.2"])
def test_reference_binding_rejects_older_controller_before_effect(managed, monkeypatch, controller):
    e = managed
    _, media, _ = setup(e, monkeypatch, controller=controller)
    calls = len(e.calls)
    with pytest.raises((UpdateError, ValueError)):
        e.manager.invoke(
            "updater_outputs_configure",
            {
                "application_id": APP,
                "request_key": "old-controller",
                "directories": {"comfyui": str(media)},
            },
        )
    assert len(e.calls) == calls


def test_shared_input_cannot_overlap_media_or_model_storage(managed, monkeypatch):
    e = managed
    _, media, _ = setup(e, monkeypatch, controller="1.0.3")
    calls = len(e.calls)
    with pytest.raises(UpdateError):
        e.manager.invoke(
            "updater_outputs_configure",
            {
                "application_id": APP,
                "request_key": "overlap-reference",
                "directories": {"comfyui": str(media), "yue2": str(media)},
            },
        )
    assert len(e.calls) == calls


def test_lora_configuration_upgrade_disconnect(managed, monkeypatch):
    from flamoris_updater_adapters.managed import Start

    e = managed
    root = e.tmp / "models"
    (root / "loras").mkdir(parents=True)
    training = e.tmp / "flamoris-lora"
    training.mkdir()
    for recipe in e.catalog["recipes"]:
        recipe["application"]["mounts"].append(
            {"source": str(root), "target": "/data/models", "read_only": True}
        )
    _, media, env = setup(e, monkeypatch, "2.5.0")
    before = (
        env.read_bytes()
        + b"FLAMORIS_PROVENANCE_SECRET="
        + b"x" * 32
        + b"\nFLAMORIS_PROVENANCE_ISSUER=hub\n"
    )
    env.write_bytes(before)
    monkeypatch.setattr("flamoris_updater_adapters.outputs.accessible_by_runtime", lambda *_: True)

    def submit(key, binding):
        return e.manager.invoke(
            "updater_lora_configure", dict(application_id=APP, request_key=key, binding=binding)
        )

    def run(job):
        e.manager.run_job(job["job_id"])
        assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "succeeded"

    ref = dict(application_id=APP, request_key="reference", directories={"comfyui": str(media)})
    run(e.manager.invoke("updater_outputs_configure", ref))
    choice = dict(
        training_directory=str(training), issuer="hub", subject="client", allow_register=True
    )
    with pytest.raises(UpdateError):
        submit("wrong", {**choice, "issuer": "other"})
    job = submit("enable", choice)
    assert submit("enable", choice)["job_id"] == job["job_id"]
    run(job)
    run(e.manager.start("update", Start(application_id=APP, release="1.1.0", request_key="next")))
    current = e.manager.journal.get("managed_app", APP)["profile"]
    assert current["input_directories"] == {"comfyui": str(media)}
    assert current["lora"] == {**choice, "recovered": {}}
    mounts = e.containers[APP]["Mounts"]
    assert {m["Destination"]: m["RW"] for m in mounts} == {
        "/data/models": False,
        "/data/models/loras": True,
        "/data/training-output/flamoris-lora": False,
        "/data/comfyui-input": True,
    }
    run(submit("disable", None))
    assert len(e.containers[APP]["Mounts"]) == 2
    assert env.read_bytes() == before


def test_files_connection_survives_upgrade_and_disconnect(managed, monkeypatch):
    import json

    from test_managed import recipe

    from flamoris_updater_adapters.managed import Start

    e = managed
    for release in ("2.7.0", "2.7.1"):
        item = recipe(release)
        item["compatible_from"] = ["1.0.0", "2.7.0"]
        e.catalog["recipes"].append(item)
    _, _, env = setup(e, monkeypatch, "2.6.0")
    before = (
        env.read_bytes()
        + b"FLAMORIS_PROVENANCE_SECRET="
        + b"x" * 40
        + b"\nFLAMORIS_PROVENANCE_ISSUER=hub\n"
    )
    env.write_bytes(before)
    token = "synthetic-private-" + "t" * 36
    binding = dict(
        origin="https://files.example",
        root_id="assets",
        prefix="characters/example",
        issuer="hub",
        subject="demo",
    )

    def submit(key, config, credential=token):
        args = dict(application_id=APP, request_key=key, binding=config)
        if config:
            args["token"] = credential
        return e.manager.invoke("updater_files_configure", args)

    def run(job):
        e.manager.run_job(job["job_id"])
        assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "succeeded"

    def upgrade(release):
        run(
            e.manager.start(
                "update", Start(application_id=APP, release=release, request_key=release)
            )
        )

    with pytest.raises(UpdateError):
        submit("old", binding)
    upgrade("2.7.0")
    with pytest.raises(UpdateError):
        submit("wrong", binding | dict(issuer="other"))
    e.fail["busy"] = True
    with pytest.raises(UpdateError, match="Finish generation"):
        submit("busy", binding)
    e.fail["busy"] = False
    first = submit("enable", binding)
    assert submit("enable", binding)["job_id"] == first["job_id"]
    with pytest.raises(UpdateError):
        submit("enable", binding, token + "y")
    run(first)
    upgrade("2.7.1")
    observed = e.containers[APP]["Config"]["Env"]
    assert "FLAMORIS_FILES_TOKEN=" + token in observed
    assert "FLAMORIS_FILES_ORIGIN=" + binding["origin"] in observed
    grants = next(v.partition("=")[2] for v in observed if v.startswith("FLAMORIS_FILES_GRANTS="))
    assert json.loads(grants) == [{k: v for k, v in binding.items() if k != "origin"}]
    assert token not in repr(e.calls)
    assert token not in repr(e.manager.invoke("updater_apps_list", {}))
    assert token not in repr(
        e.manager.invoke(
            "updater_managed_log_get", dict(application_id=APP, job_id=first["job_id"])
        )
    )
    assert token not in repr(e.manager.journal.get("managed_output_configuration", first["job_id"]))
    run(submit("rotate", binding, token + "z"))
    assert "FLAMORIS_FILES_TOKEN=" + token + "z" in e.containers[APP]["Config"]["Env"]
    run(submit("disable", None))
    assert not any(x.startswith("FLAMORIS_FILES_") for x in e.containers[APP]["Config"]["Env"])
    assert env.read_bytes() == before
