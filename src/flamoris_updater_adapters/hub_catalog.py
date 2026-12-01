"""Fixed, operator-approved MCP Hub catalog storage; no arbitrary mount editor."""

import json
import os
import stat
from pathlib import Path

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.wire import version

HUB = "flamoris-mcp-hub"
SETTING = "HUB_CATALOG_UPDATES"
TARGET = "/app/catalog-state"
VARIABLE = "FLAMORIS_MCP_HUB_CATALOG_STATE_DIR"


def supported(app):
    return app.application_id == HUB and version(app.release) >= version("1.0.4")


def location(environment_file):
    env = Path(environment_file)
    if env.name != "runtime.env" or env.parent.name != "config":
        raise ValueError("Hub catalog storage requires the managed configuration layout")
    return str(env.parent.parent / "catalog-state")


def validate(app):
    if not app.hub_catalog_state:
        return
    if not supported(app) or app.hub_catalog_state != location(app.environment_file):
        raise ValueError("Hub catalog storage must use its fixed managed directory")
    source = Path(app.hub_catalog_state)
    for mount in app.mounts:
        if any(
            left.is_relative_to(right) or right.is_relative_to(left)
            for left, right in ((source, Path(mount.source)), (Path(TARGET), Path(mount.target)))
        ):
            raise ValueError("Hub catalog storage overlaps a retained mount")


def check_storage(app, *, create=False):
    from .install import path

    if not app.hub_catalog_state:
        return
    validate(app)
    folder = Path(app.hub_catalog_state)
    path(str(folder.parent))
    if create:
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            pass
        else:
            os.chown(folder, 10001, 10001)
            created = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(created)
            finally:
                os.close(created)
            parent = os.open(folder.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
    try:
        info = folder.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 10001
            or info.st_gid != 10001
            or stat.S_IMODE(info.st_mode) != 0o700
        ):
            raise UpdateError("unsafe_storage", "Hub catalog directory ownership/mode mismatch")
    except OSError:
        raise UpdateError("unsafe_storage", "Hub catalog directory is unavailable") from None


def verify_runtime(app, observed):
    if not supported(app):
        return
    mounts = [m for m in observed.get("Mounts", []) if m.get("Destination") == TARGET]
    values = [s for s in observed.get("Config", {}).get("Env", []) if s.startswith(VARIABLE + "=")]
    source = app.hub_catalog_state
    if (
        (values != [VARIABLE + "=" + TARGET] if source else values not in ([], [VARIABLE + "="]))
        or (
            source
            and (
                len(mounts) != 1
                or mounts[0].get("Type") != "bind"
                or mounts[0].get("Source") != source
                or mounts[0].get("RW") is not True
            )
        )
        or (not source and mounts)
    ):
        raise UpdateError("outcome_unknown", "Hub catalog storage binding was not applied")


def verify_tools(client, app, headers, session):
    """Read-only fresh discovery; never applies or rolls back a catalog."""
    if not app.hub_catalog_state:
        return
    if not session:
        raise UpdateError("outcome_unknown", "Hub catalog discovery requires a session")
    bound = {**headers, "mcp-session-id": session}
    client.post(
        app.health_url,
        headers=bound,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    with client.stream(
        "POST",
        app.health_url,
        headers=bound,
        json={"jsonrpc": "2.0", "id": "catalog-health", "method": "tools/list"},
    ) as r:
        if r.status_code != 200:
            raise UpdateError("outcome_unknown", "Hub catalog discovery failed")
        total = 0
        for line in r.iter_lines():
            total += len(line.encode())
            if total > 4 * 1024 * 1024:
                break
            if line.startswith("data: "):
                line = line[6:]
            if line.startswith("{"):
                result = json.loads(line).get("result", {})
                names = {t.get("name") for t in result.get("tools", [])}
                if (
                    not result.get("nextCursor")
                    and {"hub.catalog.check", "hub.catalog.apply", "hub.catalog.rollback"} <= names
                ):
                    return
                break
    raise UpdateError("outcome_unknown", "Hub catalog tools are not advertised")
