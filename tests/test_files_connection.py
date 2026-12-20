from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.wire import dumps
from flamoris_updater_adapters import files_connection as files
from flamoris_updater_adapters.managed import MANAGED_TOOLS

TOKEN = "test-token-" + "x" * 40
CONNECTION = dict(
    origin="https://files.example:8443",
    issuer="hub",
    subject="test",
    root_id="assets",
    prefix="training/例",
)
REQUEST = dict(application_id=files.GENERATION, request_key="configuration", binding=CONNECTION)


@pytest.mark.parametrize(
    "change",
    [
        {"origin": "http://files.example"},
        {"origin": "https://user@files.example"},
        {"origin": "https://files.example/path"},
        {"origin": "https://files.example:65536"},
        {"origin": "https://files.example\nTOKEN=value"},
        {"root_id": "/root"},
        {"prefix": "../other"},
        {"prefix": ""},
        {"prefix": "//host/folder"},
        {"prefix": "a/.secret"},
        {"prefix": "x\\y"},
        {"prefix": "abc/"},
        {"prefix": "x\ny"},
        {"issuer": ""},
        {"subject": "*"},
        {"credential_id": "job-" + "a" * 32},
    ],
)
def test_reject_unbounded_settings(change):
    with pytest.raises(ValidationError):
        files.Connection.model_validate(CONNECTION | change)


def test_secret_is_write_only_and_request_identity_includes_it():
    model = MANAGED_TOOLS["updater_files_configure"][0]
    request = model(**REQUEST, token=TOKEN)
    assert TOKEN not in repr(request) and TOKEN.encode() not in dumps(request)
    assert request.request_digest() != model(**REQUEST, token=TOKEN + "a").request_digest()
    for token in ("short", TOKEN + "\n", None):
        with pytest.raises(ValidationError):
            model(**REQUEST, token=token)
    with pytest.raises(ValidationError):
        model(**(REQUEST | {"binding": None}), token=TOKEN)
    assert model(**(REQUEST | {"binding": None})).binding is None


def test_files_runtime(tmp_path):
    env = tmp_path / "runtime.env"
    env.write_text("FLAMORIS_PROVENANCE_ISSUER=hub\nFLAMORIS_PROVENANCE_SECRET=" + "t" * 40 + "\n")
    env.chmod(0o600)
    binding = files.Binding(**CONNECTION, credential_id="job-" + "1" * 32)
    app = SimpleNamespace(
        application_id=files.GENERATION,
        release="2.7.0",
        files_connection=binding,
        environment_file=str(env),
    )
    files.save(tmp_path, binding, files.ConfigureFiles(**REQUEST, token=TOKEN).token)
    argv = files.arguments(tmp_path, app)
    assert argv[0] == "--env-file" and TOKEN not in repr(argv)
    path = files.location(tmp_path, binding)
    assert path.stat().st_mode & 0o777 == 0o600
    lines = path.read_text().splitlines()
    assert len(lines) == 3 and lines[-1] == "FLAMORIS_FILES_TOKEN=" + TOKEN
    files.verify(tmp_path, app, {"Config": {"Env": lines}})
    with pytest.raises(UpdateError):
        files.verify(tmp_path, app, {"Config": {"Env": lines[:-1]}})
    with pytest.raises(UpdateError):
        files.verify(tmp_path, app, {"Config": {"Env": lines + lines}})
    app.release = "2.6.0"
    with pytest.raises(ValueError):
        files.validate(app)
    app.release = "2.7.0"
    path.chmod(0o644)
    with pytest.raises(UpdateError):
        files.arguments(tmp_path, app)
    path.chmod(0o600)
    env.write_text(env.read_text() + "FLAMORIS_FILES_ORIGIN=https://other.example\n")
    with pytest.raises(UpdateError):
        files.arguments(tmp_path, app)
