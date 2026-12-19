from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from flamoris_update_core.errors import UpdateError
from flamoris_updater_adapters import lora
from flamoris_updater_adapters.install import Mount
from flamoris_updater_adapters.outputs import check_directory


def app(tmp_path, write=True):
    source = tmp_path / "flamoris-lora"
    root = tmp_path / "models"
    return SimpleNamespace(
        application_id="flamoris-generation-mcp",
        components={"flamoris-generation-controller": "2.5.0"},
        mounts=[Mount(source=str(root), target="/data/models", read_only=True)],
        lora=lora.Binding(
            training_directory=str(source), issuer="hub", subject="client", allow_register=write
        ),
    )


@pytest.mark.parametrize("write", [True, False])
def test_arguments_and_observation(tmp_path, write):
    profile = app(tmp_path, write)
    args = lora.arguments(profile)
    mounts = [args[i + 1] for i, v in enumerate(args) if v == "--mount"]
    assert mounts == [
        f"type=bind,src={tmp_path}/flamoris-lora,dst={lora.WEIGHTS},readonly",
        f"type=bind,src={tmp_path}/models/loras,dst={lora.LORAS}" + ("" if write else ",readonly"),
    ]
    env = [args[i + 1] for i, v in enumerate(args) if v == "--env"]
    assert all(str(tmp_path) not in v for v in env)
    observed = {
        "Config": {"Env": env},
        "Mounts": [
            dict(Type="bind", Source=s, Destination=t, RW=not ro)
            for s, t, ro in [*lora.bindings(profile), (profile.mounts[0].source, lora.MODELS, True)]
        ],
    }
    lora.verify(profile, observed)
    observed["Mounts"][0]["RW"] = True
    with pytest.raises(UpdateError):
        lora.verify(profile, observed)
    observed["Mounts"][0]["RW"] = False
    env.pop()
    with pytest.raises(UpdateError):
        lora.verify(profile, observed)


def test_only_known_bindings(tmp_path):
    for source in [
        "/etc/flamoris-lora",
        "relative/flamoris-lora",
        str(tmp_path / "models/flamoris-lora"),
        str(tmp_path / "output"),
    ]:
        profile = app(tmp_path)
        profile.lora = profile.lora.model_copy(update=dict(training_directory=source))
        with pytest.raises(ValueError):
            lora.bindings(profile)
    profile = app(tmp_path)
    profile.components["flamoris-generation-controller"] = "2.4.0"
    with pytest.raises(ValueError):
        lora.bindings(profile)
    for change in [
        dict(subject="bad\nkey"),
        dict(allow_register=1),
        dict(legacy_jobs=["a" * 32]),
        dict(target="/tmp"),
    ]:
        with pytest.raises(ValidationError):
            lora.Binding.model_validate({**profile.lora.model_dump(), **change})


def test_symlink_and_separation(tmp_path):
    directory = tmp_path / "flamoris-lora"
    directory.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(UpdateError):
        check_directory(str(directory), [], read_only=True)
    with pytest.raises(UpdateError):
        check_directory(str(directory), [tmp_path], read_only=True)
