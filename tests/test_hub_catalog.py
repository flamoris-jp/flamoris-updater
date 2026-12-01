"""Only the managed Hub's fixed private state bind can be explicitly enabled."""

import copy
import json
import os

import httpx
import pytest
from pydantic import ValidationError
from test_managed import managed as managed
from test_managed import recipe

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.wire import digest
from flamoris_updater_adapters.hub_catalog import (
    HUB,
    SETTING,
    TARGET,
    VARIABLE,
    verify_runtime,
    verify_tools,
)
from flamoris_updater_adapters.install import DockerApplication
from flamoris_updater_adapters.managed import Recipe, Start


def profile():
    root = "/srv/example/apps/flamoris-mcp-hub"
    return {
        "application_id": HUB,
        "release": "1.0.4",
        "kind": "docker",
        "container_name": HUB,
        "image_id": digest(b"image"),
        "image_archive": {"path": "/srv/example/image.tar", "digest": digest(b"archive")},
        "environment_file": root + "/config/runtime.env",
        "directories": [{"path": root + "/config"}],
        "files": [
            {
                "source": {"path": "/srv/example/env", "digest": digest(b"env"), "private": True},
                "destination": root + "/config/runtime.env",
            }
        ],
        "health_url": "http://127.0.0.1:8769/mcp",
        "hub_catalog_state": root + "/catalog-state",
    }


@pytest.mark.parametrize(
    "fault", ["other_app", "old_release", "other_path", "overlap_host", "overlap_target"]
)
def test_catalog_binding_rejects_arbitrary_targets(fault):
    raw = profile()
    if fault == "other_app":
        raw["application_id"] = "example-app"
    elif fault == "old_release":
        raw["release"] = "1.0.3"
    elif fault == "other_path":
        raw["hub_catalog_state"] = "/etc/private"
    else:
        raw["mounts"] = [
            {
                "source": raw["hub_catalog_state"] if fault == "overlap_host" else "/srv/other",
                "target": "/app" if fault == "overlap_target" else "/data",
                "read_only": True,
            }
        ]
    with pytest.raises(ValidationError):
        DockerApplication.model_validate(raw)


def test_release_recipe_cannot_enable_catalog_administration():
    candidate = recipe("1.0.4", HUB)
    candidate["application"]["hub_catalog_state"] = "${root}/catalog-state"
    with pytest.raises(ValidationError):
        Recipe.model_validate(candidate)


@pytest.mark.parametrize(
    "fault", [None, "missing", "readonly", "foreign", "environment", "duplicate"]
)
def test_runtime_receipt_checks_actual_mount_and_environment(fault):
    app = DockerApplication.model_validate(profile())
    actual = {
        "Config": {"Env": [VARIABLE + "=" + TARGET]},
        "Mounts": [
            {"Destination": TARGET, "Source": app.hub_catalog_state, "Type": "bind", "RW": True}
        ],
    }
    if fault == "missing":
        actual["Mounts"] = []
    elif fault == "readonly":
        actual["Mounts"][0]["RW"] = False
    elif fault == "foreign":
        actual["Mounts"][0]["Source"] = "/srv/foreign"
    elif fault == "environment":
        actual["Config"]["Env"] = []
    elif fault == "duplicate":
        actual["Config"]["Env"] *= 2
    if fault is None:
        verify_runtime(app, actual)
    else:
        with pytest.raises(UpdateError):
            verify_runtime(app, actual)


def test_disabled_legacy_binding_accepts_absent_variable_but_rejects_extra_mount():
    app = DockerApplication.model_validate({**profile(), "hub_catalog_state": ""})
    verify_runtime(app, {"Config": {"Env": []}, "Mounts": []})
    with pytest.raises(UpdateError):
        verify_runtime(app, {"Mounts": [{"Destination": TARGET}]})


@pytest.mark.parametrize("missing", [False, True])
def test_catalog_tool_probe_is_readonly_and_fails_missing_tools(missing):
    app = DockerApplication.model_validate(profile())
    calls = []

    def respond(request):
        calls.append(json.loads(request.content))
        assert request.headers["mcp-session-id"] == "session"
        if calls[-1]["method"] == "notifications/initialized":
            return httpx.Response(202)
        names = ["hub.catalog.check", "hub.catalog.apply", "hub.catalog.rollback"]
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": "catalog-health",
                "result": {"tools": [{"name": n} for n in (names[:1] if missing else names)]},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        if missing:
            with pytest.raises(UpdateError):
                verify_tools(client, app, {}, "session")
        else:
            verify_tools(client, app, {}, "session")
    assert [c["method"] for c in calls] == ["notifications/initialized", "tools/list"]


def setup_hub(e):
    e.catalog["recipes"] = [recipe(v, HUB) for v in ("1.0.3", "1.0.4", "1.0.5", "1.0.6")]
    for item in e.catalog["recipes"]:
        item["compatible_from"] = ["1.0.3", "1.0.4", "1.0.5"]
    e.manager.configure("https://releases.example.invalid/catalog.json")
    job = e.manager.start(
        "install",
        Start(
            application_id=HUB,
            release="1.0.3",
            request_key="hub-install",
            settings={"TOKEN": "keep-private-value"},
        ),
    )
    e.manager.run_job(job["job_id"])
    e.manager.start_setup(HUB)
    e.manager.complete(HUB)


@pytest.mark.skipif(os.geteuid() != 0, reason="Protected state/ownership runs in root CI")
def test_enable_retain_and_disable_preserve_snapshots_and_configuration(managed):
    e = managed
    setup_hub(e)
    env = e.tmp / "apps" / HUB / "config/runtime.env"
    saved = env.read_bytes()
    settings = (e.manager.state / "settings" / HUB / "values.json").read_bytes()
    original = copy.deepcopy(e.manager.journal.get("managed_app", HUB)["profile"])
    folder = e.tmp / "apps" / HUB / "catalog-state"
    for release, choice in (("1.0.4", "1"), ("1.0.5", None), ("1.0.6", "0")):
        job = e.manager.start(
            "update",
            Start(
                application_id=HUB,
                release=release,
                request_key="hub-" + release,
                settings={SETTING: choice} if choice is not None else {},
            ),
        )
        e.manager.run_job(job["job_id"])
        record = e.manager.journal.get("managed_job", job["job_id"])
        assert record["phase"] == "succeeded", record.get("error")
        app = e.manager.journal.get("managed_app", HUB)["profile"]
        assert app["hub_catalog_state"] == ("" if choice == "0" else str(folder))
        for name in ("mounts", "directories", "environment_file", "network", "ports"):
            assert app[name] == original[name]
        assert env.read_bytes() == saved
        assert (e.manager.state / "settings" / HUB / "values.json").read_bytes() == settings
        if release == "1.0.4":
            assert folder.stat().st_uid == 10001 and folder.stat().st_mode & 0o777 == 0o700
            (folder / "snapshot.json").write_text("retained")
        else:
            assert (folder / "snapshot.json").read_text() == "retained"


@pytest.mark.skipif(os.geteuid() != 0, reason="Protected manager flow runs in root CI")
@pytest.mark.parametrize(
    "settings", [{SETTING: "yes"}, {SETTING: "/etc/private"}, {SETTING: "1", "TOKEN": "changed"}]
)
def test_update_rejects_unscoped_settings_before_effects(managed, settings):
    setup_hub(managed)
    before = len(managed.calls)
    with pytest.raises(UpdateError):
        managed.manager.start(
            "update",
            Start(
                application_id=HUB, release="1.0.4", request_key="invalid-choice", settings=settings
            ),
        )
    assert len(managed.calls) == before


@pytest.mark.skipif(os.geteuid() != 0, reason="Protected directory checks run in root CI")
@pytest.mark.parametrize("fault", ["symlink", "wrong_owner", "wrong_mode"])
def test_unsafe_existing_storage_never_stops_the_current_hub(managed, fault):
    e = managed
    setup_hub(e)
    folder = e.tmp / "apps" / HUB / "catalog-state"
    target = e.tmp / "unrelated"
    target.mkdir()
    (target / "keep").write_text("preserve")
    if fault == "symlink":
        folder.symlink_to(target, target_is_directory=True)
    else:
        folder.mkdir(mode=0o700)
        if fault == "wrong_mode":
            os.chown(folder, 10001, 10001)
            folder.chmod(0o755)
    before = len(e.calls)
    job = e.manager.start(
        "update",
        Start(
            application_id=HUB, release="1.0.4", request_key="unsafe-state", settings={SETTING: "1"}
        ),
    )
    e.manager.run_job(job["job_id"])
    record = e.manager.journal.get("managed_job", job["job_id"])
    assert record["phase"] == "recovery_required" and record["error"] == "unsafe_storage"
    assert not any(c[1] == "stop" for c in e.calls[before:])
    assert e.containers[HUB]["State"]["Running"]
    assert (target / "keep").read_text() == "preserve"
