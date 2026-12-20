"""Real settings/journal/Web/MCP plus controlled Docker/systemd effects.

Root filesystem checks run in the dedicated CI job. No deployed applications,
system units, shared databases or external runtimes are touched by these tests.
"""

import copy
import io
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from starlette.testclient import TestClient
from test_interfaces import mcp_call

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.owner_cli import serve_connection
from flamoris_update_core.wire import digest, dumps, loads
from flamoris_updater_adapters.install import Installer
from flamoris_updater_adapters.managed import Catalog, Manager, Start
from flamoris_updater_adapters.recipes import build_recipe
from flamoris_updater_adapters.setup import BootstrapConfig, LocalCoordinator, bootstrap, dispatch
from flamoris_updater_adapters.web import create_app

pytestmark = pytest.mark.skipif(
    os.geteuid() != 0, reason="Protected administrator filesystem flow runs in root CI"
)


@pytest.mark.parametrize("tampered", [False, True])
def test_private_repository_catalog_and_payload_share_managed_digest_checks(
    tmp_path, monkeypatch, tampered
):
    base = "https://github.com/example/private/releases/download/v1.0"
    monkeypatch.setenv("GH_TOKEN", "existing-github-token")
    candidate = recipe()
    candidate["downloads"]["image.tar"]["url"] = base + "/image.tar"
    catalog = Catalog.model_validate({"catalog_version": 1, "recipes": [candidate]})
    payloads = {1: dumps(catalog), 2: b"tampered" if tampered else b"image"}

    def serve(request):
        if request.url.host == "github.com":
            assert "authorization" not in request.headers
            return httpx.Response(404)
        assert request.url.host == "api.github.com"
        assert request.headers["authorization"] == "Bearer existing-github-token"
        if request.url.path.endswith("/tags/v1.0"):
            return httpx.Response(200, json={"id": 9, "tag_name": "v1.0"})
        if request.url.path.endswith("/9/assets"):
            return httpx.Response(
                200,
                json=[
                    {
                        "id": asset_id,
                        "name": name,
                        "state": "uploaded",
                        "size": len(payloads[asset_id]),
                    }
                    for asset_id, name in [(1, "catalog.json"), (2, "image.tar")]
                ],
            )
        return httpx.Response(200, content=payloads[int(request.url.path.rsplit("/", 1)[-1])])

    manager = Manager(
        tmp_path / "state",
        tmp_path / "apps",
        client=httpx.Client(transport=httpx.MockTransport(serve)),
    )
    manager.configure(base + "/catalog.json")
    assert manager.catalog(refresh=True) == catalog
    item = catalog.recipes[0].downloads["image.tar"]
    destination = tmp_path / "image.tar"
    if tampered:
        with pytest.raises(UpdateError) as error:
            manager._download(item.url, 1024, destination, item.digest)
        assert error.value.code == "artifact_mismatch"
    else:
        manager._download(item.url, 1024, destination, item.digest)
        assert destination.read_bytes() == b"image"
    assert "existing-github-token" not in dumps(manager.catalog()).decode()


@pytest.mark.parametrize("tampered", [False, True])
def test_github_catalog_and_app_payload_follow_checked_redirects(tmp_path, tampered):
    base = "https://github.com/example/apps/releases/download/initial"
    cdn = "https://release-assets.githubusercontent.com/github-production-release-asset/1/"
    candidate = recipe()
    candidate["downloads"]["image.tar"]["url"] = base + "/image.tar"
    catalog = Catalog.model_validate({"catalog_version": 1, "recipes": [candidate]})
    requests = []

    def serve(request):
        requests.append(str(request.url))
        filename = request.url.path.rsplit("/", 1)[-1]
        if request.url.host == "github.com":
            return httpx.Response(302, headers={"Location": cdn + filename})
        assert request.url.host == "release-assets.githubusercontent.com"
        raw = (
            dumps(catalog) if filename == "catalog.json" else b"tampered" if tampered else b"image"
        )
        return httpx.Response(200, content=raw)

    manager = Manager(
        tmp_path / "state",
        tmp_path / "apps",
        client=httpx.Client(transport=httpx.MockTransport(serve)),
    )
    manager.configure(base + "/catalog.json")
    assert manager.catalog() == catalog
    assert manager.catalog(refresh=True) == catalog
    item = catalog.recipes[0].downloads["image.tar"]
    destination = tmp_path / "image.tar"
    if tampered:
        with pytest.raises(UpdateError) as error:
            manager._download(item.url, 1024, destination, item.digest)
        assert error.value.code == "artifact_mismatch"
    else:
        manager._download(item.url, 1024, destination, item.digest)
        assert destination.read_bytes() == b"image"
    assert requests == [
        base + "/catalog.json",
        cdn + "catalog.json",
        base + "/catalog.json",
        cdn + "catalog.json",
        base + "/image.tar",
        cdn + "image.tar",
    ]


def test_managed_rejected_redirect_does_not_create_payload(tmp_path):
    requests = []
    url = "https://github.com/example/apps/releases/download/initial/image.tar"

    def serve(request):
        requests.append(str(request.url))
        return httpx.Response(302, headers={"Location": "http://evil.invalid/file"})

    manager = Manager(
        tmp_path / "state",
        tmp_path / "apps",
        client=httpx.Client(transport=httpx.MockTransport(serve)),
    )
    destination = tmp_path / "image.tar"
    with pytest.raises(UpdateError):
        manager._download(url, 1024, destination, digest(b"image"))
    assert requests == [url]
    assert not destination.exists()


APP = "flamoris-generation-mcp"
ORIGIN = "http://127.0.0.1:8764"


def recipe(release="1.0.0", application=APP):
    image = digest((application + release).encode())
    return {
        "application_id": application,
        "release": release,
        "platform": "linux/amd64",
        "compatible_from": ["1.0.0", "1.1.0", "1.2.0"],
        "settings": [{"key": "TOKEN", "label": "接続トークン", "secret": True, "required": True}],
        "downloads": {
            "image.tar": {
                "url": "https://releases.example.invalid/" + application + "/" + release + ".tar",
                "digest": digest(b"image"),
            }
        },
        "generated": {
            "runtime.env": "FLAMORIS_HTTP_HOST=127.0.0.1\nFLAMORIS_INTELLIGENCE_HTTP_HOST=127.0.0.1\nTOKEN=$TOKEN\n"
        },
        "application": {
            "kind": "docker",
            "application_id": application,
            "release": release,
            "image_id": image,
            "image_archive": {"path": "${package}/image.tar", "digest": digest(b"image")},
            "container_name": application,
            "environment_file": "${root}/config/runtime.env",
            "directories": [
                {"path": "${root}/config"},
                {"path": "${root}/data", "uid": 10001, "gid": 10001},
            ],
            "files": [
                {
                    "source": {
                        "path": "${package}/runtime.env",
                        "digest": "generated",
                        "private": True,
                    },
                    "destination": "${root}/config/runtime.env",
                }
            ],
            "mounts": [{"source": "${root}/data", "target": "/data", "read_only": False}],
            "health_url": "http://127.0.0.1:18765/healthz",
        },
    }


@pytest.fixture
def managed(tmp_path, monkeypatch):
    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    # Some local containers map root alone. CI exercises actual UID changes;
    # local tests retain the command contract and byte/layout verification.
    original_chown = os.chown

    def chown(filename, uid, gid):
        try:
            original_chown(filename, uid, gid)
        except OSError as error:
            if error.errno != 22:
                raise

    monkeypatch.setattr(os, "chown", chown)
    catalog = {
        "catalog_version": 1,
        "recipes": [recipe(v) for v in ["1.0.0", "1.1.0", "1.2.0", "1.3.0"]],
    }
    calls = []
    containers = {}
    fail = {"health": False, "stop": False}

    app = None

    def command(argv, timeout=300):
        calls.append(argv)
        if argv[1:3] == ["container", "ls"]:
            if "--filter" in argv:
                image = argv[argv.index("--filter") + 1].removeprefix("ancestor=")
                return "\n".join(n for n, c in containers.items() if c["Image"] == image).encode()
            return "\n".join(containers).encode()
        if argv[1:3] == ["image", "ls"]:
            return "\n".join(r["application"]["image_id"] for r in catalog["recipes"]).encode()
        if argv[1:3] == ["image", "rm"]:
            assert not any(c["Image"] == argv[-1] for c in containers.values())
            if fail.get("image_rm"):
                raise OSError("PRIVATE RAW DOCKER ERROR")
        if argv[1:3] == ["image", "inspect"]:
            return json.dumps(
                [
                    {
                        "Id": app.image_id,
                        "Os": "linux",
                        "Architecture": "amd64",
                        "Config": {
                            "Labels": {
                                "org.opencontainers.image.version": app.release,
                                "org.opencontainers.image.title": app.application_id,
                                "net.flamoris.components": json.dumps(
                                    app.components or {"flamoris-generation-controller": "1.0.0"}
                                ),
                            }
                        },
                    }
                ]
            ).encode()
        if argv[1] == "stop":
            if fail["stop"]:
                raise OSError("private diagnostic")
            containers[argv[-1]]["State"]["Running"] = False
        if argv[1] == "rename":
            containers[argv[3]] = containers.pop(argv[2])
        if argv[1] in {"run", "create"}:
            if argv[1] == "create":
                assert "--detach" not in argv
            containers[app.container_name] = {
                "Image": app.image_id,
                "State": {"Running": argv[1] == "run"},
                "Config": {
                    "Env": [
                        argv[i + 1]
                        for i, a in enumerate(argv)
                        if a == "--env" and "=" in argv[i + 1]
                    ]
                    + [
                        line
                        for i, a in enumerate(argv)
                        if a == "--env-file" and Path(argv[i + 1]).name.startswith("files-job-")
                        for line in Path(argv[i + 1]).read_text().splitlines()
                    ]
                },
                "Mounts": [
                    {
                        "Type": "bind",
                        "Source": source,
                        "Destination": destination.removesuffix(",readonly"),
                        "RW": not destination.endswith(",readonly"),
                    }
                    for source, destination in [
                        (
                            argv[i + 1].split(",src=", 1)[1].split(",dst=", 1)[0],
                            argv[i + 1].split(",dst=", 1)[1],
                        )
                        for i, a in enumerate(argv)
                        if a == "--mount"
                        and argv[i + 1].split(",dst=", 1)[1]
                        in {
                            "/data/music-output",
                            "/data/comfyui-input",
                            "/app/catalog-state",
                            "/data/models/loras",
                            "/data/models/loras,readonly",
                            "/data/training-output/flamoris-lora,readonly",
                            "/data/models,readonly",
                        }
                    ]
                ],
            }
        if argv[1] == "start":
            containers[argv[-1]]["State"]["Running"] = True
        if argv[1:3] == ["container", "inspect"]:
            return json.dumps(containers[argv[-1]]).encode()
        if argv[1:3] == ["container", "rm"]:
            del containers[argv[-1]]
        return b""

    def installer(cfg):
        nonlocal app
        app = cfg.applications[0]

        def health(_):
            if fail["health"]:
                raise UpdateError("outcome_unknown")

        return Installer(cfg, command=command, health=health, unit_directory=tmp_path / "units")

    def http(request):
        if request.url.path == "/catalog.json":
            return httpx.Response(200, content=dumps(catalog))
        if request.url.path == "/api/v1/generation/system.health":
            return httpx.Response(
                200, json={"busy": fail.get("busy", False), "active_job_id": None}
            )
        return httpx.Response(200, content=b"image")

    client = httpx.Client(transport=httpx.MockTransport(http))
    manager = Manager(
        tmp_path / "manager",
        tmp_path / "apps",
        installer=installer,
        cleanup_command=command,
        client=client,
    )
    return SimpleNamespace(
        manager=manager,
        catalog=catalog,
        calls=calls,
        containers=containers,
        fail=fail,
        tmp=tmp_path,
    )


def install(e, application=APP):
    job = e.manager.start(
        "install",
        Start(
            application_id=application,
            release="1.0.0",
            request_key="install-" + application,
            settings={"TOKEN": "keep-private-value"},
        ),
    )
    e.manager.run_job(job["job_id"])
    assert (
        e.manager.invoke("updater_managed_job_get", {"job_id": job["job_id"]})["phase"]
        == "awaiting_setup"
    )
    return job


def failed_stage(e):
    # Root-only user namespaces cannot chown to 10001; use an actual root-owned
    # recipe for recovery metadata tests. Normal installation CI covers 10001.
    for candidate in e.catalog["recipes"]:
        for directory in candidate["application"]["directories"]:
            directory.update(uid=0, gid=0)
    e.manager.configure("https://releases.example.invalid/catalog.json")
    factory = e.manager.installer

    def failed(cfg):
        instance = factory(cfg)

        def stage(_app):
            raise UpdateError("outcome_unknown")

        instance._stage = stage
        return instance

    e.manager.installer = failed
    job = e.manager.start(
        "install",
        Start(
            application_id=APP,
            release="1.0.0",
            request_key="failed-stage",
            settings={"TOKEN": "keep-private-value"},
        ),
    )
    e.manager.run_job(job["job_id"])
    e.manager.installer = factory
    assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "recovery_required"
    return job


def test_stage_recovery_retains_configuration_and_job_evidence(managed):
    from flamoris_updater_adapters.docker_stage_recovery import recover

    e = managed
    job = failed_stage(e)
    env = e.tmp / "apps" / APP / "config/runtime.env"
    before = env.read_bytes()
    calls = len(e.calls)
    assert recover(e.manager, job["job_id"])["applied"] is False
    assert not any(c[1] in {"load", "create", "run"} for c in e.calls[calls:])
    assert recover(e.manager, job["job_id"], apply=True)["phase"] == "awaiting_setup"
    assert env.read_bytes() == before
    assert e.manager.journal.get("managed_app", APP)["job_id"] == job["job_id"]
    recovered = e.manager.journal.get("managed_job", job["job_id"])
    assert recovered["recovered_failure"]["error"] == "outcome_unknown"
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    with pytest.raises(UpdateError):
        recover(e.manager, job["job_id"], apply=True)


@pytest.mark.parametrize(
    "change", ["configuration", "container", "later_step", "settings", "archive"]
)
def test_stage_recovery_refuses_changed_or_later_state(managed, change):
    from flamoris_updater_adapters.docker_stage_recovery import recover

    from flamoris_updater_adapters.journal import Journal

    e = managed
    job = failed_stage(e)
    if change == "configuration":
        (e.tmp / "apps" / APP / "config/runtime.env").write_bytes(b"modified")
    elif change == "container":
        e.containers[APP] = {"Image": "other", "State": {"Running": False}}
    elif change == "settings":
        (e.tmp / "manager/settings" / APP / "values.json").write_bytes(dumps({"TOKEN": "changed"}))
    elif change == "archive":
        (e.tmp / "manager/packages" / job["job_id"] / "image.tar").write_bytes(b"changed")
    else:
        journal = Journal(e.tmp / "manager/installer")
        record = journal.get("initial_install", APP)
        record["step"] = "provision"
        with journal.transaction() as db:
            journal.put("initial_install", APP, record, db)
    calls = len(e.calls)
    with pytest.raises(UpdateError):
        recover(e.manager, job["job_id"], apply=True)
    assert not any(c[1] in {"load", "create", "run"} for c in e.calls[calls:])
    assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "recovery_required"


def test_resolved_runtime_id_is_persisted_for_setup(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    factory = e.manager.installer
    actual = digest(b"containerd-runtime")

    def installer(cfg):
        instance = factory(cfg)
        stage, command = instance._stage, instance.command

        def resolve(app):
            stage(app)
            return app.model_copy(update={"image_id": actual})

        def execute(argv, **kwargs):
            result = command(argv, **kwargs)
            if argv[1] in {"run", "create"}:
                e.containers[APP]["Image"] = argv[-1]
            return result

        instance._stage, instance.command = resolve, execute
        return instance

    e.manager.installer = installer
    job = install(e)
    assert e.manager.journal.get("managed_app", APP)["profile"]["image_id"] == actual
    assert e.manager.layout(APP, job["job_id"])["candidate"]["image_id"] == actual
    e.manager.start_setup(APP)
    e.manager.complete(APP)


def update(e, release):
    job = e.manager.start(
        "update", Start(application_id=APP, release=release, request_key="update-" + release)
    )
    e.manager.run_job(job["job_id"])
    return e.manager.journal.get("managed_job", job["job_id"])


def test_empty_setup_install_update_keeps_settings_data_and_one_previous(managed):
    e = managed
    assert e.manager.invoke("updater_apps_list", {})["items"] == []
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    env = e.tmp / "apps" / APP / "config/runtime.env"
    retained = env.read_bytes()
    data = e.tmp / "apps" / APP / "data/history"
    data.write_bytes(b"irreplaceable")
    # App setup may edit its retained configuration independently of recipe inputs.
    env.write_bytes(retained + b"SETUP_FINISHED=yes\n")
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    for release in ["1.1.0", "1.2.0", "1.3.0"]:
        assert update(e, release)["phase"] == "succeeded"
        record = e.manager.journal.get("managed_app", APP)
        assert record["release"] == release and not record["older"]
        assert len(e.containers) == 2
        assert env.read_bytes() == retained + b"SETUP_FINISHED=yes\n"
        assert data.read_bytes() == b"irreplaceable"
    assert record["previous"]["release"] == "1.2.0"
    e.manager.delete_previous(APP)
    assert list(e.containers) == [APP]
    assert env.exists() and data.read_bytes() == b"irreplaceable"
    public = dumps(e.manager.invoke("updater_apps_list", {})) + dumps(
        e.manager.invoke("updater_managed_history", {})
    )
    assert b"keep-private-value" not in public


def test_later_second_application_does_not_import_existing_or_require_all_apps(managed):
    e = managed
    second = "flamoris-intelligence-mcp"
    e.catalog["recipes"].append(recipe(application=second))
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    install(e, second)
    e.manager.start_setup(second)
    e.manager.complete(second)
    assert set(e.containers) == {APP, second}
    before = len(e.calls)
    with pytest.raises(UpdateError, match="Operation rejected"):
        e.manager.start(
            "install",
            Start(
                application_id=APP,
                release="1.0.0",
                request_key="other",
                settings={"TOKEN": "value"},
            ),
        )
    assert len(e.calls) == before


def test_dependency_only_blocks_actual_provider_and_incoming_consumer(managed):
    e = managed
    second = "flamoris-intelligence-mcp"
    consumer = recipe(application=second)
    consumer["dependencies"] = {APP: {"min_inclusive": "1.0.0", "max_exclusive": "1.1.0"}}
    e.catalog["recipes"].append(consumer)
    e.manager.configure("https://releases.example.invalid/catalog.json")
    args = Start(
        application_id=second, release="1.0.0", request_key="consumer", settings={"TOKEN": "value"}
    )
    with pytest.raises(UpdateError) as failure:
        e.manager.start("install", args)
    assert failure.value.code == "incompatible_dependency"
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    install(e, second)
    e.manager.start_setup(second)
    e.manager.complete(second)
    with pytest.raises(UpdateError) as failure:
        update(e, "1.1.0")
    assert failure.value.code == "incompatible_dependency"


@pytest.mark.parametrize("stage", ["stop", "health"])
def test_failed_update_keeps_every_previous_and_never_cleans_or_replays(managed, stage):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    assert update(e, "1.1.0")["phase"] == "succeeded"
    previous = copy.deepcopy(e.manager.journal.get("managed_app", APP)["previous"])
    e.fail[stage] = True
    job = update(e, "1.2.0")
    assert job["phase"] == "recovery_required"
    assert previous["container"] in e.containers
    assert not any(c[1:3] == ["container", "rm"] for c in e.calls)
    assert "private diagnostic" not in dumps(job).decode()
    count = len(e.calls)
    e.manager.run_job(job["job_id"])
    assert len(e.calls) == count
    with pytest.raises(UpdateError) as failure:
        e.manager.delete_previous(APP)
    assert failure.value.code == "busy"


def test_idempotency_conflict_and_changed_release_are_rejected(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    args = Start(
        application_id=APP, release="1.0.0", request_key="stable", settings={"TOKEN": "value"}
    )
    first = e.manager.start("install", args)
    assert e.manager.start("install", args)["job_id"] == first["job_id"]
    with pytest.raises(UpdateError) as failure:
        e.manager.start("install", args.model_copy(update={"settings": {"TOKEN": "different"}}))
    assert failure.value.code == "idempotency_conflict"
    before = e.manager.catalog()
    e.catalog["recipes"][0]["generated"]["runtime.env"] += "BAD=yes\n"
    assert e.manager.catalog(refresh=True) == before
    assert e.manager.catalog_errors
    assert e.manager.start("install", args)["job_id"] == first["job_id"]


def test_changed_queued_recipe_stops_before_effects_and_records_failure(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    job = e.manager.start(
        "install",
        Start(application_id=APP, release="1.0.0", request_key="corrupt", settings={"TOKEN": "x"}),
    )
    recorded = e.manager.journal.get("managed_recipe", job["job_id"])
    recorded["generated"]["runtime.env"] += "CHANGED=yes\n"
    e.manager.persist("managed_recipe", job["job_id"], recorded)
    e.manager.run_job(job["job_id"])
    failed = e.manager.journal.get("managed_job", job["job_id"])
    assert failed["phase"] == "recovery_required"
    assert failed["error"] == "journal_corrupt"
    assert not e.calls
    e.manager.run_job(job["job_id"])
    assert not e.calls


@pytest.mark.parametrize("value", ["${root}/../escape", "/etc/escape"])
def test_recipe_destinations_cannot_escape_application_root(managed, value):
    e = managed
    e.catalog["recipes"][0]["application"]["directories"][0]["path"] = value
    e.catalog["recipes"][0]["application"]["files"][0]["destination"] = value + "/runtime.env"
    e.catalog["recipes"][0]["application"]["environment_file"] = value + "/runtime.env"
    e.manager.configure("https://releases.example.invalid/catalog.json")
    job = e.manager.start(
        "install",
        Start(
            application_id=APP, release="1.0.0", request_key="escape", settings={"TOKEN": "value"}
        ),
    )
    e.manager.run_job(job["job_id"])
    assert e.manager.journal.get("managed_job", job["job_id"])["phase"] == "recovery_required"
    assert not e.calls


def test_cleanup_cannot_delete_data_via_corrupted_retained_pointer(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    record = e.manager.journal.get("managed_app", APP)
    data = e.tmp / "apps" / APP / "data"
    record["previous"] = {"kind": "native", "release": "1.0.0", "path": str(data)}
    e.manager.persist("managed_app", APP, record)
    with pytest.raises(UpdateError):
        e.manager.delete_previous(APP)
    assert data.exists()


def coordinator(e):
    class Direct:
        def call(self, packet):
            return loads(dispatch(e.manager, packet["action"], dumps(packet["body"])))

    cfg = BootstrapConfig(
        state_directory=str(e.tmp / "web"),
        helper_state_directory=str(e.tmp / "manager"),
        root=str(e.tmp / "apps"),
        socket_path=str(e.tmp / "ipc" / "manager.sock"),
        service_uid=10002,
        service_gid=10002,
        public_origin=ORIGIN,
    )
    c = LocalCoordinator(cfg, client=Direct())
    return c


def test_web_setup_then_web_mcp_cli_share_the_same_jobs(managed, monkeypatch, capfd):
    from flamoris_updater_adapters.cli import main

    e = managed
    c = coordinator(e)
    with TestClient(create_app(c, ORIGIN, run_worker=False), base_url=ORIGIN) as client:
        assert "リポジトリのカタログ" in client.get("/").text
        assert (
            client.post(
                "/api/v1/tools/updater_catalog_add",
                json={"url": "https://releases.example.invalid/catalog.json"},
            ).status_code
            == 200
        )
        headers = {}
        args = {
            "application_id": APP,
            "release": "1.0.0",
            "request_key": "all-interfaces",
            "settings": {"TOKEN": "private-test-value"},
        }
        job = client.post("/api/v1/tools/updater_install", json=args, headers=headers).json()
        assert job["phase"] == "accepted"
        token = ""
        result = mcp_call(
            client, token, "tools/call", {"name": "updater_install", "arguments": args}
        )
        assert result.status_code == 200, result.text
        assert result.json()["result"]["structuredContent"]["job_id"] == job["job_id"]
        monkeypatch.setattr("flamoris_updater_adapters.config.Endpoint.client", lambda _: client)
        main(
            [
                "job",
                "--url",
                ORIGIN,
                "--job-id",
                job["job_id"],
            ]
        )
        assert json.loads(capfd.readouterr().out)["job_id"] == job["job_id"]
        e.manager.run_job(job["job_id"])
        assert (
            client.post(
                "/api/v1/tools/updater_install_start", json={"application_id": APP}, headers=headers
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/tools/updater_install_complete",
                json={"application_id": APP},
                headers=headers,
            ).status_code
            == 200
        )
        changed = {"application_id": APP, "release": "1.1.0", "request_key": "mcp-update"}
        result = mcp_call(
            client, token, "tools/call", {"name": "updater_update", "arguments": changed}
        )
        update_job = result.json()["result"]["structuredContent"]
        e.manager.run_job(update_job["job_id"])
        assert (
            client.post(
                "/api/v1/tools/updater_managed_job_get",
                json={"job_id": update_job["job_id"]},
                headers=headers,
            ).json()["phase"]
            == "succeeded"
        )


def test_manager_socket_peer_checks_precede_configuration_or_operations(managed):
    e = managed
    for allowed in [[], [os.geteuid()]]:
        left, right = socket.socketpair()
        thread = threading.Thread(
            target=serve_connection, args=(right, e.manager, allowed, lambda: None, dispatch)
        )
        thread.start()
        raw = dumps(
            {
                "action": "configure",
                "body": {"catalog_url": "https://releases.example.invalid/catalog.json"},
            }
        )
        left.sendall(struct.pack("!I", len(raw)) + raw)
        size = struct.unpack("!I", left.recv(4))[0]
        response = loads(left.recv(size))
        thread.join(3)
        left.close()
        right.close()
        assert response == (
            {"error": "forbidden", "message": "Operation rejected"}
            if not allowed
            else {"configured": True}
        )


@pytest.mark.parametrize("prefix", ["", "/updater"])
def test_bootstrap_writes_only_new_services_with_unprivileged_web_and_local_helper(
    tmp_path, monkeypatch, prefix
):
    monkeypatch.setattr(os, "chown", lambda *_: None)
    units = tmp_path / "units"
    units.mkdir()
    executable = tmp_path / "flamoris-updater-service"
    executable.write_text("installed package launcher")
    executable.chmod(0o755)
    calls = []

    def command(argv):
        calls.append(argv)
        return b"isolated-test-setup-token-long-value\n" if argv[0] == "/usr/bin/setpriv" else b""

    base = tmp_path / "state"
    result = bootstrap(
        base,
        tmp_path / "apps",
        ORIGIN,
        command=command,
        account=SimpleNamespace(pw_uid=10002, pw_gid=10002),
        executable=str(executable),
        unit_directory=str(units),
        base_path=prefix,
    )
    assert result["url"] == ORIGIN + (prefix + "/" if prefix else "")
    assert "User=10002" in (units / "flamoris-updater.service").read_text()
    cfg = json.loads((base / "setup.json").read_bytes())
    assert cfg["base_path"] == prefix
    assert cfg["listen_host"] == "127.0.0.1" and cfg["service_uid"] == 10002
    assert "setup_token" not in result
    assert not any(call[0] == "/usr/bin/setpriv" for call in calls)
    with pytest.raises(UpdateError):
        bootstrap(base, tmp_path / "apps", ORIGIN, command=command)


def test_all_portable_recipes_compile_without_operator_profile_json(managed):
    from flamoris_updater_adapters.install import VERSIONS

    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    for application, release in VERSIONS.items():
        item = {
            "application_id": application,
            "release": release,
            "platform": "linux/amd64",
            "image_id": digest(b"image-id"),
            "files": {
                n: digest(b"image") for n in ["image.tar", "db/01_schema.sql", "manager.whl"]
            },
        }
        built = build_recipe(item, "https://releases.example.invalid/candidate")
        with e.manager.journal.transaction() as db:
            e.manager.journal.put(
                "manager_catalog",
                "current",
                {"catalog_version": 1, "recipes": [built.model_dump()]},
                db,
            )
        args = Start(
            application_id=application,
            release=release,
            request_key=application,
            settings={
                "ADMIN_DSN": "postgresql://admin@database.example.invalid/postgres",
                "PGHOST": "database.example.invalid",
            }
            if application in {"flamoris-ai-agent", "flamoris-studio"}
            else {},
        )
        job = e.manager.start("install", args)
        compiled = e.manager._profile(built, job["job_id"])
        assert compiled.applications[0].application_id == application
        e.manager.persist("managed_job", job["job_id"], {**job, "phase": "succeeded"})


def wheel(release):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        prefix = "flamoris_gpu_node_manager-" + release + ".dist-info/"
        archive.writestr(
            prefix + "METADATA",
            "Metadata-Version: 2.1\nName: flamoris-gpu-node-manager\nVersion: " + release + "\n",
        )
        archive.writestr(
            prefix + "WHEEL",
            "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        archive.writestr(prefix + "RECORD", "")
        archive.writestr(
            prefix + "entry_points.txt", "[console_scripts]\ngpu-node-manager = fake_manager:main\n"
        )
        archive.writestr("fake_manager.py", "def main():\n    return None\n")
    return buffer.getvalue()


def test_native_real_offline_venvs_keep_runtime_profiles_and_only_one_previous(
    tmp_path, monkeypatch
):
    app = "flamoris-gpu-node-manager"
    releases = ["1.2.0", "1.3.0", "1.4.0"]
    blobs = {release: wheel(release) for release in releases}
    recipes = []
    interpreter = tmp_path / "python312"
    binary = str(Path(sys.executable).resolve())
    interpreter.write_text(
        "#!/usr/bin/python3\nimport os,sys\nos.execv("
        + repr(binary)
        + ",["
        + repr(binary)
        + ",*sys.argv[1:]])\n"
    )
    interpreter.chmod(0o755)
    for release in releases:
        filename = "flamoris_gpu_node_manager-" + release + "-py3-none-any.whl"
        built = build_recipe(
            {
                "application_id": app,
                "release": release,
                "platform": "linux/amd64",
                "compatible_from": releases[: releases.index(release)],
                "files": {filename: digest(blobs[release])},
            },
            "https://releases.example.invalid/" + release,
        )
        spec = built.application.copy()
        spec["python"] = str(interpreter)
        recipes.append(built.model_copy(update={"application": spec}))
    catalog = Catalog(catalog_version=1, recipes=recipes)

    def http(request):
        if request.url.path == "/catalog.json":
            return httpx.Response(200, content=dumps(catalog))
        return httpx.Response(200, content=blobs[request.url.path.split("/")[1]])

    units = tmp_path / "units"
    units.mkdir()
    active = set()

    def installer(cfg):
        def command(argv, timeout=300):
            if argv[0] == "/usr/bin/systemctl":
                if argv[1] in {"start", "enable"} and (argv[1] == "start" or "--now" in argv):
                    active.update(u.name for u in cfg.applications[0].units)
                if argv[1] == "stop":
                    active.clear()
                if argv[1] == "is-active":
                    return b"active" if argv[2] in active else b"inactive"
                return b""
            return subprocess.check_output(argv, stderr=subprocess.DEVNULL, timeout=timeout)

        return Installer(cfg, command=command, health=lambda _: None, unit_directory=str(units))

    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    manager = Manager(
        tmp_path / "manager",
        tmp_path / "apps",
        installer=installer,
        client=httpx.Client(transport=httpx.MockTransport(http)),
    )
    manager.configure("https://releases.example.invalid/catalog.json")
    job = manager.start(
        "install", Start(application_id=app, release=releases[0], request_key="native")
    )
    manager.run_job(job["job_id"])
    assert manager.journal.get("managed_job", job["job_id"])["phase"] == "awaiting_setup", (
        manager.journal.get("managed_job", job["job_id"])
    )
    assert not active
    runtime = tmp_path / "apps" / app / "runtimes" / "operator.yaml"
    runtime.write_text("operator-owned runtime settings")
    manager.start_setup(app)
    manager.complete(app)
    for release in releases[1:]:
        job = manager.start(
            "update", Start(application_id=app, release=release, request_key=release)
        )
        manager.run_job(job["job_id"])
        assert manager.journal.get("managed_job", job["job_id"])["phase"] == "succeeded"
    directory = tmp_path / "apps" / app / "releases"
    assert sorted(p.name for p in directory.iterdir()) == ["1.3.0", "1.4.0"]
    assert "releases/1.4.0/bin/gpu-node-manager" in next(units.iterdir()).read_text()
    manager.delete_previous(app)
    assert sorted(p.name for p in directory.iterdir()) == ["1.4.0"]
    assert runtime.read_text() == "operator-owned runtime settings"


def read_all_logs(manager, job):
    items, after = [], 0
    while True:
        page = manager.invoke(
            "updater_managed_log_get",
            {"application_id": APP, "job_id": job["job_id"], "after": after, "limit": 10},
        )
        items.extend(page["items"])
        if not page["has_more"]:
            return items
        after = page["next_after"]


def test_diagnostics_cover_install_setup_failed_update_and_layout(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    first = install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    initial = read_all_logs(e.manager, first)
    assert {
        "installer.files",
        "installer.stage",
        "installer.provision",
        "setup.health",
        "setup.verify_running",
    } <= {r["operation"] for r in initial}
    assert any(r["operation"] == "docker.start" and r["outcome"] == "completed" for r in initial)
    e.fail["health"] = True
    failed = update(e, "1.1.0")
    timeline = read_all_logs(e.manager, failed)
    assert any(r["operation"] == "switch" and r["outcome"] == "completed" for r in timeline)
    assert any(r["operation"] == "health" and r["outcome"] == "failed" for r in timeline)
    assert failed["failure"]["error"] == "outcome_unknown"
    layout = e.manager.invoke(
        "updater_managed_layout_get", {"application_id": APP, "job_id": failed["job_id"]}
    )
    assert layout["live_state"] is False
    assert layout["current"]["release"] == "1.0.0"
    assert layout["candidate"]["release"] == "1.1.0"
    assert layout["candidate"]["previous_layout"]["release"] == "1.0.0"
    assert layout["current"]["configuration"][0]["path"].endswith("config/runtime.env")
    assert layout["current"]["mounts"][0]["source"].endswith("data")
    assert b"keep-private-value" not in dumps(layout)
    assert b"keep-private-value" not in dumps(timeline)
    assert b"private diagnostic" not in dumps(timeline)
    for p in (e.tmp / "manager/diagnostics").glob("job-*"):
        assert b"keep-private-value" not in p.read_bytes()
    with pytest.raises(UpdateError) as mismatch:
        e.manager.invoke(
            "updater_managed_log_get",
            {"application_id": "flamoris-studio", "job_id": failed["job_id"]},
        )
    assert mismatch.value.code == "invalid_input"


def test_mcp_reads_evidence_without_an_integration_key(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    job = install(e)
    c = coordinator(e)
    with TestClient(create_app(c, ORIGIN, run_worker=False), base_url=ORIGIN) as client:
        response = mcp_call(
            client,
            "",
            "tools/call",
            {
                "name": "updater_managed_log_get",
                "arguments": {"application_id": APP, "job_id": job["job_id"]},
            },
        )
        assert response.status_code == 200
        assert not response.json()["result"]["isError"]


def test_interrupted_intent_keeps_timeline_and_is_not_replayed(managed):
    from flamoris_updater_adapters.diagnostics import event, recording

    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    job = e.manager.start(
        "install",
        Start(
            application_id=APP,
            release="1.0.0",
            request_key="interrupted-log",
            settings={"TOKEN": "keep-private-value"},
        ),
    )
    with recording(e.manager.journal, job["job_id"]):
        event("switch", "intent")
    job.update(phase="intent", step="switch")
    e.manager.persist("managed_job", job["job_id"], job)
    e.manager.stopping.set()
    e.manager.worker()
    assert not e.calls
    record = e.manager.journal.get("managed_job", job["job_id"])
    assert record["failure"]["kind"] == "interrupted"
    entries = read_all_logs(e.manager, job)
    assert entries[0]["outcome"] == "intent"
    assert entries[1]["operation"] == "job.interrupted" and entries[1]["outcome"] == "unknown"


def test_prefixed_catalog_screen_and_mcp_without_first_setup(managed):
    c = coordinator(managed)
    with TestClient(
        create_app(c, ORIGIN, run_worker=False, base_path="/updater"), base_url=ORIGIN
    ) as client:
        assert "リポジトリのカタログ" in client.get("/updater/").text
        for asset in ["managed.js", "style.css"]:
            assert client.get("/updater/static/" + asset).status_code == 200
        assert (
            client.post(
                "/updater/api/v1/tools/updater_catalog_add",
                json={"url": "https://releases.example.invalid/catalog.json"},
            ).status_code
            == 200
        )
        assert mcp_call(client, "", "tools/list", path="/updater/mcp").status_code == 200
        assert client.get("/api/v1/tools/updater_apps_list").status_code == 404


def test_repository_catalogs_refresh_independently_without_payload_copy(managed):
    e = managed
    second = "example-private-manager"
    sources = {
        "https://github.com/example/generation/releases/latest/download/catalog.json": {
            "catalog_version": 1,
            "recipes": [recipe()],
        },
        "https://catalog.example.invalid/private/catalog.json": {
            "catalog_version": 1,
            "recipes": [recipe(application=second)],
        },
    }
    requested = []

    def respond(request):
        url = str(request.url)
        requested.append(url)
        return (
            httpx.Response(200, content=dumps(sources[url]))
            if url in sources
            else httpx.Response(200, content=b"image")
        )

    e.manager.client = httpx.Client(transport=httpx.MockTransport(respond))
    urls = list(sources)
    for url in urls:
        e.manager.invoke("updater_catalog_add", {"url": url})
    assert e.manager.sources() == urls
    assert all(url in sources for url in requested)  # Catalog registration downloads no payload.
    apps = e.manager.invoke("updater_apps_list", {})["items"]
    assert {app["application_id"] for app in apps} == {APP, second}
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    install(e, second)
    e.manager.start_setup(second)
    e.manager.complete(second)
    sources[urls[0]]["recipes"].append(recipe("1.1.0"))
    e.manager.invoke("updater_apps_list", {"refresh": True})
    assert update(e, "1.1.0")["phase"] == "succeeded"
    assert e.manager.journal.get("managed_app", second)["release"] == "1.0.0"
    e.manager.invoke("updater_catalog_remove", {"url": urls[1]})
    assert e.manager.sources() == urls[:1]
    app = next(
        a
        for a in e.manager.invoke("updater_apps_list", {})["items"]
        if a["application_id"] == second
    )
    assert app["installation"]["phase"] == "succeeded" and app["releases"] == []
    assert second in e.containers


def test_catalog_conflict_and_failed_refresh_leave_existing_sources_intact(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    original = e.manager.catalog()
    changed = recipe()
    changed["downloads"]["image.tar"]["digest"] = digest(b"changed")
    e.manager.client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, content=dumps({"catalog_version": 1, "recipes": [changed]})
            )
        )
    )
    with pytest.raises(UpdateError):
        e.manager.configure("https://another.example.invalid/catalog.json")
    assert e.manager.sources() == ["https://releases.example.invalid/catalog.json"]
    assert e.manager.catalog() == original
    assert e.manager.catalog(refresh=True) == original
    assert e.manager.catalog_errors
    assert e.manager.catalog() == original


def test_legacy_single_catalog_record_still_loads_without_web_account(managed):
    e = managed
    e.manager.configure("https://releases.example.invalid/catalog.json")
    with e.manager.journal.transaction() as db:
        e.manager.journal.put(
            "manager_config", "source", {"url": "https://releases.example.invalid/catalog.json"}, db
        )
    c = coordinator(e)
    assert c.managed_invoke("local", "updater_apps_list", {})["items"]
    assert e.manager.catalog(refresh=True).recipes


def test_one_offline_repository_does_not_block_another_refresh_or_catalog_removal(managed):
    e = managed
    first = "https://first.example.invalid/catalog.json"
    second = "https://second.example.invalid/catalog.json"
    catalogs = {
        first: {"catalog_version": 1, "recipes": [recipe()]},
        second: {"catalog_version": 1, "recipes": [recipe(application="example-other-app")]},
    }
    offline = set()

    def respond(request):
        url = str(request.url)
        if url in offline:
            return httpx.Response(503)
        return httpx.Response(200, content=dumps(catalogs[url]))

    e.manager.client = httpx.Client(transport=httpx.MockTransport(respond))
    e.manager.configure(first)
    offline.add(first)
    # Registration needs only the newly selected repository, not every source online.
    e.manager.configure(second)
    catalogs[second]["recipes"].append(recipe("1.1.0", application="example-other-app"))
    refreshed = e.manager.invoke("updater_apps_list", {"refresh": True})
    assert refreshed["catalog_errors"] == [{"url": first, "error": "catalog_refresh_failed"}]
    other = next(app for app in refreshed["items"] if app["application_id"] == "example-other-app")
    assert [r["release"] for r in other["releases"]] == ["1.0.0", "1.1.0"]
    offline.add(second)
    e.manager.remove_source(first)
    assert e.manager.sources() == [second]


@pytest.mark.parametrize("token", [None, "", "x" * 40, "bad token"])
def test_optional_studio_tokens_allow_empty_but_validate_supplied_values(managed, token):
    e = managed
    candidate = recipe(application="flamoris-studio")
    candidate["settings"] = [
        {"key": key, "label": key, "secret": True, "kind": "url_password"}
        for key in ["GENERATION_TOKEN", "AGENT_TOKEN"]
    ]
    e.catalog["recipes"] = [candidate]
    e.manager.configure("https://releases.example.invalid/catalog.json")
    args = Start(
        application_id="flamoris-studio",
        release="1.0.0",
        request_key="optional-tokens",
        settings={} if token is None else {"GENERATION_TOKEN": token, "AGENT_TOKEN": token},
    )
    if token == "bad token":
        with pytest.raises(UpdateError) as error:
            e.manager.start("install", args)
        assert error.value.code == "invalid_input"
        return
    job = e.manager.start("install", args)
    assert job["phase"] == "accepted"
    stored = loads((e.manager.state / "settings/flamoris-studio/values.json").read_bytes())
    assert stored == {"GENERATION_TOKEN": token or "", "AGENT_TOKEN": token or ""}


@pytest.mark.parametrize("declared_before", [False, True])
def test_component_version_update_retains_runtime_bindings_and_operator_bytes(
    managed, declared_before
):
    e = managed
    if declared_before:
        e.catalog["recipes"][0]["application"]["components"] = {
            "flamoris-generation-controller": "1.0.0"
        }
    e.catalog["recipes"][1]["application"]["components"] = {
        "flamoris-generation-controller": "1.0.1"
    }
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    old = e.manager.journal.get("managed_app", APP)["profile"]
    env = e.tmp / "apps" / APP / "config/runtime.env"
    env.write_bytes(env.read_bytes() + b"OPERATOR_SETTING=retained\\n")
    retained = env.read_bytes()
    assert update(e, "1.1.0")["phase"] == "succeeded"
    new = e.manager.journal.get("managed_app", APP)["profile"]
    assert new["components"] == {"flamoris-generation-controller": "1.0.1"}
    assert new["mounts"] == old["mounts"]
    assert new["environment_file"] == old["environment_file"]
    assert env.read_bytes() == retained


def test_component_upgrade_does_not_permit_mount_changes(managed):
    e = managed
    e.catalog["recipes"][1]["application"]["components"] = {
        "flamoris-generation-controller": "1.0.1"
    }
    e.catalog["recipes"][1]["application"]["mounts"][0]["target"] = "/other"
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)
    calls = len(e.calls)
    result = update(e, "1.1.0")
    assert result["error"] == "invalid_profile"
    assert e.manager.journal.get("managed_app", APP)["release"] == "1.0.0"
    assert not any(call[1] in {"stop", "rename", "run", "create"} for call in e.calls[calls:])


def ready_cleanup(e):
    e.manager.configure("https://releases.example.invalid/catalog.json")
    install(e)
    e.manager.start_setup(APP)
    e.manager.complete(APP)


def test_cleanup_shared_image_keeps_previous_then_deletes_each_image_once(managed):
    e = managed
    # Two different recorded releases legitimately share one executable image.
    e.catalog["recipes"][1]["application"]["image_id"] = e.catalog["recipes"][0]["application"][
        "image_id"
    ]
    ready_cleanup(e)
    update(e, "1.1.0")
    outcome = update(e, "1.2.0")
    assert not outcome.get("cleanup_pending")
    record = e.manager.journal.get("managed_app", APP)
    shared = record["previous"]["image_id"]
    assert len(e.containers) == 2 and not record["older"]
    assert not any(c[1:3] == ["image", "rm"] and c[-1] == shared for c in e.calls)
    e.manager.delete_previous(APP)
    assert list(e.containers) == [APP]
    assert sum(c[1:3] == ["image", "rm"] and c[-1] == shared for c in e.calls) == 1


def test_cleanup_all_containers_before_images_and_external_reference_is_kept(managed):
    e = managed
    ready_cleanup(e)
    update(e, "1.1.0")
    record = e.manager.journal.get("managed_app", APP)
    older = {**record["previous"], "container": APP + "-abcdef012345"}
    e.containers[older["container"]] = {"Image": older["image_id"], "State": {"Running": False}}
    e.containers["external-container"] = {"Image": older["image_id"], "State": {"Running": False}}
    record["older"].append(older)
    e.manager.persist("managed_app", APP, record)
    start = len(e.calls)
    e.manager.delete_previous(APP)
    calls = e.calls[start:]
    assert len([c for c in calls if c[1:3] == ["container", "rm"]]) == 2
    assert not any(c[1:3] == ["image", "rm"] for c in calls)
    assert set(e.containers) == {APP, "external-container"}


def test_cleanup_reconciles_missing_targets_after_partial_failure_and_clears_jobs(managed):
    e = managed
    ready_cleanup(e)
    job = update(e, "1.1.0")
    e.fail["image_rm"] = True
    with pytest.raises(OSError):
        e.manager.delete_previous(APP)
    assert list(e.containers) == [APP]
    assert e.manager.journal.get("managed_job", job["job_id"])["cleanup_pending"]
    assert e.manager.journal.get("managed_app", APP)["previous"]
    e.fail["image_rm"] = False
    e.manager.delete_previous(APP)
    assert not e.manager.journal.get("managed_app", APP)["previous"]
    job = e.manager.journal.get("managed_job", job["job_id"])
    assert job["cleanup_pending"] is False and "cleanup_failure" not in job
    logs = dumps(read_all_logs(e.manager, job))
    assert b"PRIVATE RAW DOCKER ERROR" not in logs
    assert b'"outcome":"absent"' in logs
    assert b'"operation":"cleanup.reconciled"' in logs


@pytest.mark.parametrize("drift", ["current", "target", "image", "identity"])
def test_cleanup_preflights_all_targets_before_mutation(managed, drift):
    e = managed
    ready_cleanup(e)
    update(e, "1.1.0")
    record = e.manager.journal.get("managed_app", APP)
    older = {**record["previous"], "container": APP + "-abcdef012345"}
    record["older"].append(older)
    e.containers[older["container"]] = {"Image": older["image_id"], "State": {"Running": False}}
    if drift == "current":
        e.containers[APP]["State"]["Running"] = False
    elif drift == "target":
        e.containers[record["previous"]["container"]]["State"]["Running"] = True
    elif drift == "image":
        e.containers[record["previous"]["container"]]["Image"] = digest(b"drift")
    else:
        record["previous"]["container"] = "unmanaged"
    e.manager.persist("managed_app", APP, record)
    start = len(e.calls)
    with pytest.raises(UpdateError) as rejected:
        e.manager.delete_previous(APP)
    assert rejected.value.code == "unsafe_storage"
    assert not any(c[1:3] in [["container", "rm"], ["image", "rm"]] for c in e.calls[start:])
    assert e.manager.journal.get("managed_app", APP)["previous"]


def test_cleanup_does_not_construct_installer_or_read_db_inputs_and_keeps_active_files(managed):
    e = managed
    ready_cleanup(e)
    update(e, "1.1.0")
    record = e.manager.journal.get("managed_app", APP)
    package = e.manager.state / "packages" / record["previous"]["package_id"]
    secret = package / "private-db-input"
    secret.write_text("must-not-be-read")
    secret.chmod(0)
    # Studio's DB profile is the production case. Keep all declared inputs,
    # including an unavailable initial credential, without trying to load them.
    record["application_id"] = "flamoris-studio"
    record["profile"]["application_id"] = "flamoris-studio"
    record["profile"]["network"] = "bridge"
    record["profile"]["database"] = {
        "name": "studio",
        "owner": "studio_owner",
        "runtime_role": "studio_app",
        **{
            k: {"path": str(secret), "private": True, "digest": digest(b"unused")}
            for k in (
                "admin_dsn",
                "owner_password",
                "runtime_password",
                "studio_migration_environment",
            )
        },
    }
    e.manager.persist("managed_app", "flamoris-studio", record)

    def forbidden(_cfg):
        pytest.fail("Executable cleanup must not create an Installer or read private inputs")

    e.manager.installer = forbidden
    e.manager.delete_previous("flamoris-studio")
    assert package.exists() and secret.stat().st_mode & 0o777 == 0
    assert list(e.containers) == [APP]


def test_cleanup_observes_missing_image_before_reconciling_retained_pointers(managed):
    e = managed
    ready_cleanup(e)
    job = update(e, "1.1.0")
    record = e.manager.journal.get("managed_app", APP)
    del e.containers[record["previous"]["container"]]
    original = e.manager.cleanup_command

    def command(argv, **kwargs):
        if argv[1:3] == ["image", "ls"]:
            return b""
        return original(argv, **kwargs)

    e.manager.cleanup_command = command
    start = len(e.calls)
    e.manager.delete_previous(APP)
    assert not any(c[1:3] == ["image", "rm"] for c in e.calls[start:])
    assert not e.manager.journal.get("managed_app", APP)["previous"]
    events = read_all_logs(e.manager, job)
    assert any(v["operation"] == "cleanup.image" and v["outcome"] == "absent" for v in events)


def test_installation_support_stays_in_manager_staging_without_execution(tmp_path):
    import base64
    from uuid import uuid4

    from flamoris_update_core.wire import digest

    def unexpected_request(request):
        raise AssertionError("File staging must not download or execute anything")

    with httpx.Client(transport=httpx.MockTransport(unexpected_request)) as client:
        manager = Manager(tmp_path / "manager", tmp_path / "apps", client=client)
        content = b"#!/bin/sh\nexit 99\n"
        identity = str(uuid4())
        manager.invoke(
            "updater_transfer_begin",
            {
                "transfer_id": identity,
                "application_id": "example-app",
                "file_name": "setup.sh",
                "size_bytes": len(content),
                "sha256": digest(content),
            },
        )
        manager.invoke(
            "updater_transfer_write",
            {
                "transfer_id": identity,
                "offset": 0,
                "data_base64": base64.b64encode(content).decode(),
                "chunk_sha256": digest(content),
            },
        )
        assert (
            manager.invoke("updater_transfer_finish", {"transfer_id": identity})["phase"] == "ready"
        )
        payload = manager.state / "transfers" / identity / "payload"
        assert payload.read_bytes() == content
        assert payload.stat().st_mode & 0o777 == 0o400
        assert not list(manager.root.iterdir())
        assert manager.journal.list("managed_job") == []
        assert manager.journal.list("managed_app") == []
