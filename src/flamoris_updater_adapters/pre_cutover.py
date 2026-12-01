"""Close a failed Docker update only after proving that cutover never started.

No candidate is reconstructed, replayed, activated or deleted. The only write is
an atomic terminal Job/receipt transaction after fresh read-only verification.
"""

import json
import socket
import time

from pydantic import Field

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.models import ID, Digest, Model
from flamoris_update_core.wire import decode, digest, dumps, loads

from .diagnostics import JOB, MAX_EVENTS
from .install import Configuration, DockerApplication
from .journal import exclusive


class RecoveryCheck(Model):
    application_id: ID
    job_id: str = Field(pattern=JOB)


class RecoveryClose(RecoveryCheck):
    verification_digest: Digest


STEPS = {"download", "verify_current", "verify_migration_input", "stage"}
OPERATIONS = {
    "download": {"download", "artifact.download", "configuration.generate"},
    "verify_current": {"verify_current", "docker.container.inspect"},
    "verify_migration_input": {"verify_migration_input"},
    "artifact.verify": {"artifact.verify"},
    "stage": {
        "stage",
        "docker.load",
        "docker.image.inspect",
        "docker.image",
        "docker.image.resolve",
        "hub.catalog_storage.prepare",
    },
}


def reject():
    raise UpdateError("recovery_required", "Safe pre-cutover closure could not be verified")


def evidence(manager, job):
    """Require the full bounded, contiguous timeline, never just its last step."""
    with manager.journal.connection() as db:
        head = manager.journal.get("managed_log_head", job["job_id"], db)
        rows = db.execute(
            "SELECT id,payload FROM records WHERE kind='managed_log' AND id LIKE ? "
            "ORDER BY id LIMIT ?",
            (job["job_id"] + ":%", MAX_EVENTS + 1),
        ).fetchall()
    if not head or not 1 <= len(rows) <= MAX_EVENTS or head["sequence"] != len(rows):
        reject()
    entries = []
    for sequence, row in enumerate(rows, 1):
        entry = loads(row["payload"])
        if (
            row["id"] != f"{job['job_id']}:{sequence:08d}"
            or entry.get("sequence") != sequence
            or entry.get("job_id") != job["job_id"]
            or entry.get("log_version") != 1
        ):
            reject()
        operation, outcome, step = entry.get("operation"), entry.get("outcome"), entry.get("step")
        details = entry.get("details", {})
        if operation == "job.accepted" and sequence == 1 and step is None:
            if outcome != "recorded" or any(
                details.get(k) != job.get(k)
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
            ):
                reject()
        elif operation == "job.state" and step is None:
            if details.get("step") not in STEPS or outcome not in {
                "intent",
                "running",
                "recovery_required",
            }:
                reject()
            if outcome == "recovery_required" and sequence != len(rows):
                reject()
        elif operation == "layout.candidate" and step is None and outcome == "recorded":
            pass
        elif (
            not isinstance(step, str)
            or operation not in OPERATIONS.get(step.split("/", 1)[0], set())
            or outcome not in {"intent", "completed", "failed", "verified"}
        ):
            reject()
        entries.append(entry)
    last = entries[-1]
    if (
        entries[0].get("operation") != "job.accepted"
        or last.get("operation") != "job.state"
        or last.get("outcome") != "recovery_required"
        or last["details"].get("step") != job["step"]
        or last["details"].get("error") != job.get("error")
    ):
        reject()
    return entries


def recover(manager, args, *, close=False):
    from .managed import Recipe

    with exclusive(manager.state / "manager.lock"):
        job = manager.journal.get("managed_job", args.job_id)
        if not job or job.get("application_id") != args.application_id:
            raise UpdateError("invalid_input")
        if close and job.get("phase") == "failed_safe":
            receipt = manager.journal.get("managed_pre_cutover", args.job_id)
            if receipt and receipt["verification_digest"] == args.verification_digest:
                manager.journal.flush_export()
                return {k: v for k, v in receipt.items() if k != "_revision"}
            raise UpdateError("operation_conflict")
        if (
            job.get("action") != "update"
            or job.get("phase") != "recovery_required"
            or job.get("step") not in STEPS
            or job.get("host") != socket.gethostname()
            or job.get("platform") != manager.hardware()
            or job.get("retained_candidate")
        ):
            reject()
        with manager.journal.connection() as db:
            busy = db.execute(
                "SELECT 1 FROM records WHERE kind='managed_job' AND id!=? "
                "AND json_extract(payload,'$.phase') IN ('accepted','running','intent','recovery_required') LIMIT 1",
                (args.job_id,),
            ).fetchone()
        if busy:
            raise UpdateError("busy")
        raw = manager.journal.get("managed_recipe", args.job_id)
        if not raw:
            reject()
        recipe = decode(Recipe, dumps({k: v for k, v in raw.items() if k != "_revision"}))
        if (
            digest(dumps(recipe)) != job.get("recipe")
            or (recipe.application_id, recipe.release, recipe.platform)
            != (job["application_id"], job["release"], job["platform"])
            or recipe.application.get("kind") != "docker"
        ):
            reject()
        installed = manager.journal.get("managed_app", args.application_id)
        if (
            not installed
            or installed.get("phase") != "succeeded"
            or installed.get("release") != job.get("from_release")
            or installed.get("job_id") == args.job_id
            or installed.get("profile", {}).get("kind") != "docker"
        ):
            reject()
        entries = evidence(manager, job)
        # The failed recipe may not render at all. Inspect only the retained
        # registered runtime; candidate downloads and generated files stay put.
        app = decode(DockerApplication, dumps(installed["profile"]))
        if (app.application_id, app.release) != (args.application_id, installed["release"]):
            reject()
        cfg = Configuration(
            install_profile_version=1,
            expected_hostname=socket.gethostname(),
            platform=manager.hardware(),
            state_directory=str(manager.state / "installer"),
            applications=[app],
        )
        installer = manager.installer(cfg)
        installer._verify_running(app)
        installer.health(app)
        observed = json.loads(
            installer.command(
                [
                    "/usr/bin/docker",
                    "container",
                    "inspect",
                    "--format",
                    "{{json .}}",
                    app.container_name,
                ]
            )
        )
        if (
            observed.get("Image") != app.image_id
            or observed.get("State", {}).get("Running") is not True
        ):
            reject()
        binding = digest(
            dumps(
                {
                    "job": job,
                    "installation": installed,
                    "recipe": recipe.model_dump(),
                    "timeline": entries,
                    "runtime": observed,
                }
            )
        )
        result = dict(
            job_id=args.job_id,
            application_id=args.application_id,
            phase="verified_pre_cutover",
            applied=False,
            verification_digest=binding,
            current_release=app.release,
            failed_release=job["release"],
        )
        if not close:
            return result
        if args.verification_digest != binding:
            raise UpdateError("revision_conflict", "Recheck recovery after state changes")
        result.update(phase="failed_safe", applied=True, closed_at=int(time.time()))
        terminal = {**job, "phase": "failed_safe", "recovery": result}
        # No external write/effect follows verification. Terminal state, receipt
        # and audit event commit together. A lost reply returns the same receipt.
        with manager.journal.transaction() as db:
            if manager.journal.get("managed_app", args.application_id, db) != installed:
                raise UpdateError("revision_conflict")
            manager.journal.put("managed_pre_cutover", args.job_id, result, db, expected=0)
            manager.journal.put("managed_job", args.job_id, terminal, db, expected=job["_revision"])
            manager.journal.event(db, "managed_pre_cutover_closed", args.job_id, "failed_safe")
        manager.journal.flush_export()
        return result
