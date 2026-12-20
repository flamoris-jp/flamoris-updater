"""A single operator-owned Files origin, credential and signed Generation grant."""

import re
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.models import Model
from flamoris_update_core.wire import digest, dumps, version

from .config import protected_read
from .journal import durable_write, protected_dir
from .lora import Identity
from .outputs import GENERATION

ORIGIN = "FLAMORIS_FILES_ORIGIN"
TOKEN = "FLAMORIS_FILES_TOKEN"
GRANTS = "FLAMORIS_FILES_GRANTS"


class Connection(Model):
    origin: str = Field(max_length=270)
    issuer: Identity
    subject: Identity
    root_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,47}$")
    prefix: str = Field(min_length=1, max_length=1022)

    @field_validator("origin")
    @classmethod
    def https_origin(cls, value):
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", value):
            raise ValueError("Use an HTTPS origin without a path")
        url = urlsplit(value)
        if (
            url.port == 0
            or not url.hostname
            or any(
                not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                for part in url.hostname.split(".")
            )
        ):
            raise ValueError("Invalid Files host or port")
        return value

    @field_validator("prefix")
    @classmethod
    def folder(cls, value):
        if re.search(r"[\\:\x00-\x1f\x7f]", value) or any(
            not part or part.startswith(".") or len(part.encode()) > 240
            for part in value.split("/")
        ):
            raise ValueError("Use a relative Files folder")
        return value


class Binding(Connection):
    credential_id: str = Field(pattern=r"^job-[a-f0-9]{32}$")


class ConfigureFiles(Model):
    application_id: Literal["flamoris-generation-mcp"]
    request_key: str = Field(min_length=1, max_length=128)
    binding: Connection | None
    token: SecretStr | None = Field(default=None, exclude=True, repr=False)

    @model_validator(mode="after")
    def credential(self):
        if (self.binding is None) != (self.token is None) or (
            self.token is not None
            and not re.fullmatch(r"[!-~]{32,512}", self.token.get_secret_value())
        ):
            raise ValueError("Supply a new Files service token only when connecting")
        return self

    def request_digest(self):
        # Bind retries to the original credential without journaling it.
        payload = self.model_dump()
        if self.token is not None:
            payload["token"] = self.token.get_secret_value()
        return digest(dumps({"action": "configure_files", "arguments": payload}))


def validate(app):
    if app.files_connection and (
        app.application_id != GENERATION or version(app.release) < (2, 7, 0)
    ):
        raise ValueError("Files import requires Generation MCP 2.7.0 or newer")


def check(app):
    from .install import environment

    if not app.files_connection:
        return
    validate(app)
    env = environment(protected_read(app.environment_file, private=True))
    if (
        not env.get("FLAMORIS_PROVENANCE_SECRET")
        or env.get("FLAMORIS_PROVENANCE_ISSUER") != app.files_connection.issuer
        or any(k in env for k in (ORIGIN, TOKEN, GRANTS))
    ):
        raise UpdateError("invalid_profile", "Check signed provenance and existing Files settings")


def location(state, binding):
    # Only the helper chooses this directory and identifier. Never accept a path.
    return Path(state) / "settings" / GENERATION / ("files-" + binding.credential_id + ".env")


def render(binding, token):
    grant = binding.model_dump(include={"issuer", "subject", "root_id", "prefix"})
    return (
        f"{ORIGIN}={binding.origin}\n{GRANTS}={dumps([grant]).decode()}\n{TOKEN}={token}\n"
    ).encode()


def save(state, binding, token):
    dest = location(state, binding)
    protected_dir(dest.parent)
    if dest.exists():
        raise UpdateError("operation_conflict")
    durable_write(dest, render(binding, token.get_secret_value()))


def read(state, binding):
    from .diagnostics import ACTIVE
    from .install import environment

    raw = protected_read(str(location(state, binding)), private=True, limit=16384)
    values = environment(raw)
    token = values.get(TOKEN, "")
    if not re.fullmatch(r"[!-~]{32,512}", token) or raw != render(binding, token):
        raise UpdateError("invalid_profile", "Invalid private Files configuration")
    if log := ACTIVE.get():
        log.secrets.append(token)
    return values


def arguments(state, app):
    if not app.files_connection:
        return []
    check(app)
    read(state, app.files_connection)
    return ["--env-file", str(location(state, app.files_connection))]


def verify(state, app, observed):
    if not app.files_connection:
        return
    env = observed.get("Config", {}).get("Env") or []
    for key, value in read(state, app.files_connection).items():
        if [v for v in env if v.startswith(key + "=")] != [key + "=" + value]:
            raise UpdateError("outcome_unknown", "Files environment mismatch")
