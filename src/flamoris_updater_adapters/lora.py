"""Operator-only Generation LoRA bindings. Controller owns all model operations."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.models import Model
from flamoris_update_core.wire import dumps, loads, version

from .outputs import GENERATION, check_directory, directory_syntax

MODELS = "/data/models"
LORAS = MODELS + "/loras"
OUTPUT = "/data/training-output"
WEIGHTS = OUTPUT + "/flamoris-lora"
GRANTS = "FLAMORIS_LORA_GRANTS"
ROOT = "FLAMORIS_COMFYUI_OUTPUT_ROOT"
Identity = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]


class Receipt(Model):
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    bytes: int = Field(gt=0, le=256 * 1024**2)
    pairs: int = Field(gt=0, le=2**31 - 1)


class Binding(Model):
    training_directory: str = Field(max_length=4096)
    issuer: Identity
    subject: Identity
    allow_register: bool
    recovered: dict[Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")], Receipt] = Field(
        default_factory=dict, max_length=16
    )


class ConfigureLora(Model):
    application_id: Literal["flamoris-generation-mcp"]
    request_key: str = Field(min_length=1, max_length=128)
    binding: Binding | None


def overlaps(a, b):
    return Path(a).is_relative_to(b) or Path(b).is_relative_to(a)


def bindings(app):
    config = app.lora
    if not config:
        return []
    if app.application_id != GENERATION or version(
        (app.components or {}).get("flamoris-generation-controller", "0.0.0")
    ) < version("2.5.0"):
        raise ValueError("LoRA registration requires Generation Controller 2.5.0 or newer")
    roots = [m for m in app.mounts if overlaps(m.target, MODELS)]
    if (
        len(roots) != 1
        or roots[0].target != MODELS
        or not roots[0].read_only
        or any(overlaps(m.target, OUTPUT) for m in app.mounts)
    ):
        raise ValueError("A single read-only catalog and separate training mount are required")
    training = config.training_directory
    directory_syntax(training)
    if Path(training).name != "flamoris-lora" or training.startswith("//"):
        raise ValueError("Select only the flamoris-lora output subdirectory")
    models = str(Path(roots[0].source) / "loras")
    directory_syntax(models)
    if models.startswith("//") or any(
        overlaps(training, m.source) or (m.target != MODELS and overlaps(models, m.source))
        for m in app.mounts
    ):
        raise ValueError("LoRA storage overlaps an existing source")
    return [(training, WEIGHTS, True), (models, LORAS, not config.allow_register)]


def environment_values(app):
    grant = app.lora.model_dump(exclude={"training_directory"})
    return {ROOT: OUTPUT, GRANTS: dumps([grant]).decode()}


def check(app, protected):
    from .config import protected_read
    from .install import environment

    if not app.lora:
        return
    env = environment(protected_read(app.environment_file, private=True))
    dirs = loads(env.get("FLAMORIS_MODEL_DIRS", "{}").encode())
    if (
        not env.get("FLAMORIS_PROVENANCE_SECRET")
        or env.get("FLAMORIS_PROVENANCE_ISSUER") != app.lora.issuer
        or env.get("FLAMORIS_MODEL_ROOT", MODELS) != MODELS
        or "lora" in dirs
        or env.get(GRANTS, "[]") != "[]"
        or env.get(ROOT)
    ):
        raise UpdateError("invalid_profile", "Check signed provenance and existing model settings")
    for source, _, read_only in bindings(app):
        check_directory(source, protected, read_only=read_only)


def arguments(app):
    if not app.lora:
        return []
    args = []
    for source, target, ro in bindings(app):
        args.extend(
            ["--mount", f"type=bind,src={source},dst={target}" + (",readonly" if ro else "")]
        )
    for key, value in environment_values(app).items():
        args.extend(["--env", key + "=" + value])
    return args


def verify(app, observed):
    if not app.lora:
        return
    mounts = observed.get("Mounts") or []
    parent = next(m for m in app.mounts if m.target == MODELS)
    for source, target, ro in [(parent.source, MODELS, True), *bindings(app)]:
        found = [m for m in mounts if m.get("Destination") == target]
        if (
            len(found) != 1
            or found[0].get("Type") != "bind"
            or found[0].get("Source") != source
            or found[0].get("RW") is not (not ro)
        ):
            raise UpdateError("outcome_unknown", "LoRA mount mismatch")
    env = observed.get("Config", {}).get("Env") or []
    for key, value in environment_values(app).items():
        if [v for v in env if v.startswith(key + "=")] != [key + "=" + value]:
            raise UpdateError("outcome_unknown", "LoRA environment mismatch")
