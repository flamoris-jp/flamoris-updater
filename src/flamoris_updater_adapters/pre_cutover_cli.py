"""Offline pre-cutover closure for an older Updater already blocked by failure.

Run from a reviewed candidate runtime, with all three installed Updater services
inactive. It reads the existing setup and journals without bootstrap or replay.
"""

import argparse
import os
import sys
from pathlib import Path

from flamoris_update_core.errors import UpdateError
from flamoris_update_core.wire import decode, dumps

from .config import protected_read
from .install import run
from .managed import Manager
from .pre_cutover import RecoveryCheck, RecoveryClose, recover
from .setup import BootstrapConfig

UNITS = (
    "flamoris-updater.service",
    "flamoris-updater-manager.service",
    "flamoris-updater-supervisor.service",
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", required=True)
    parser.add_argument("--application", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verification-digest")
    args = parser.parse_args(argv)
    if args.apply != bool(args.verification_digest):
        parser.error("Use --apply with the digest returned by the read-only check")
    try:
        if os.geteuid() != 0:
            raise UpdateError("forbidden")
        request = {"application_id": args.application, "job_id": args.job}
        if args.apply:
            request["verification_digest"] = args.verification_digest
        request = decode(RecoveryClose if args.apply else RecoveryCheck, dumps(request))
        for unit in UNITS:
            for prop, expected in (("LoadState", b"loaded"), ("ActiveState", b"inactive")):
                if (
                    run(
                        ["/usr/bin/systemctl", "show", unit, "--property=" + prop, "--value"]
                    ).strip()
                    != expected
                ):
                    raise UpdateError(
                        "busy", "All three installed Updater services must be inactive"
                    )
        # Bootstrap setup is intentionally readable by the unprivileged Web
        # service (normally 0644). It must remain root-owned and non-writable
        # by others; it is not one of the private credential files.
        cfg = decode(BootstrapConfig, protected_read(args.setup, root_only=True))
        if not (Path(cfg.helper_state_directory) / "journal.sqlite").is_file():
            raise UpdateError("invalid_input", "Use the existing installed Updater journal")
        manager = Manager(cfg.helper_state_directory, cfg.root, self_configuration=cfg)
        result = recover(manager, request, close=args.apply)
        print(dumps(result).decode())
    except Exception as error:
        result = (
            error.public()
            if isinstance(error, UpdateError)
            else {
                "error": "outcome_unknown",
                "message": "Inspect the durable Job; no effect is retried",
            }
        )
        sys.stderr.write(dumps(result).decode() + "\n")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
