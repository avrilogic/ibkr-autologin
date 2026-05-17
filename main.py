"""CLI entry-point for IBKR Auto-Login."""

import argparse
import logging
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore[no-reuse-def]

_CONFIG_PATH = Path(__file__).parent / "config.toml"

logger = logging.getLogger(__name__)


def _load_config() -> dict:
    if not _CONFIG_PATH.exists():
        print(f"Error: config.toml not found at {_CONFIG_PATH}", file=sys.stderr)
        sys.exit(1)
    with _CONFIG_PATH.open("rb") as fh:
        return tomllib.load(fh)


def _require_username(config: dict) -> str:
    username: str = config["login"]["username"]
    if not username:
        print(
            "Error: [login] username is not set in config.toml. "
            "Run '--setup' or edit the file directly.",
            file=sys.stderr,
        )
        sys.exit(1)
    return username


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        level=level,
    )


def main() -> None:
    """Parse arguments and dispatch to setup wizard, service monitor, or one-shot login."""
    parser = argparse.ArgumentParser(
        prog="ibkr-autologin",
        description="Automated login for Interactive Brokers TWS / IB Gateway.",
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Run the interactive setup wizard to store credentials.",
    )
    parser.add_argument(
        "--service",
        action="store_true",
        help="Run as a persistent service: keep TWS alive and re-login automatically.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    args = parser.parse_args()

    _configure_logging(args.verbose)

    # ── Setup wizard ──────────────────────────────────────────────────
    if args.setup:
        from src.setup_wizard import run_setup
        run_setup()
        return

    # ── Load config + credentials (shared by both remaining modes) ────
    config = _load_config()
    username = _require_username(config)

    try:
        from src.credentials import CredentialError, load_all
        creds = load_all(username)
    except CredentialError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    # ── Service mode ─────────────────────────────────────────────────
    if args.service:
        from src.service import ServiceMonitor
        logger.info("Starting service monitor. Press Ctrl+C to stop.")
        try:
            ServiceMonitor(config, creds).run()
        except KeyboardInterrupt:
            logger.info("Service monitor stopped.")
        return

    # ── One-shot login ────────────────────────────────────────────────
    try:
        from src.launcher import ensure_running
        ensure_running(config)

        from src.login_flow import run_login_flow
        success = run_login_flow(config, creds)
        if success:
            print("✓ Login successful.")
        else:
            print("Error: login flow failed.", file=sys.stderr)
            sys.exit(1)

    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
