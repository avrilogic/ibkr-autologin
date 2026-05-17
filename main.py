"""CLI entry-point for IBKR Auto-Login."""

import argparse
import logging
import sys
from pathlib import Path

# Python 3.11+ ships tomllib; older versions need the tomli back-port.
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


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        level=level,
    )


def main() -> None:
    """Parse arguments and run either the setup wizard or the auto-login flow."""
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
        "--verbose",
        action="store_true",
        help="Enable DEBUG-level logging.",
    )
    args = parser.parse_args()

    _configure_logging(args.verbose)

    if args.setup:
        from src.setup_wizard import run_setup
        run_setup()
        return

    # --- Auto-login flow ---
    config = _load_config()
    username: str = config["login"]["username"]
    if not username:
        print(
            "Error: [login] username is not set in config.toml. "
            "Run '--setup' or edit the file directly.",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        from src.credentials import CredentialError, load_all
        creds = load_all(username)
    except CredentialError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    try:
        from src.launcher import ensure_running
        ensure_running(config)

        from src.window_finder import WindowNotFoundError, wait_for_window

        # Login window — title varies by locale (e.g. "Anmelden" in German)
        login_handle = wait_for_window(
            r".*Login.*|.*IB Gateway.*|.*Anmelden.*",
            timeout=config["timeouts"]["login_window_sec"],
        )

        from src.automator import fill_login, fill_totp

        fill_login(login_handle, creds["username"], creds["password"])

        # TOTP window — title varies by TWS version and locale
        totp_handle = wait_for_window(
            r".*Second Factor.*|.*Security Code.*|.*Two.?Factor.*|.*Sicherheitscode.*|.*Zwei.?Faktor.*",
            timeout=config["timeouts"]["totp_window_sec"],
        )

        from src.totp import get_valid_token

        token = get_valid_token(
            creds["totp_secret"],
            min_remaining_sec=config["timeouts"]["totp_min_remaining_sec"],
        )
        fill_totp(totp_handle, token)

        # Main window — title contains account number + "Interactive Brokers"
        # e.g. "U12345678 Interactive Brokers" or "Trader Workstation"
        wait_for_window(
            r".*Interactive Brokers.*|.*Trader Workstation.*|.*IB Gateway.*",
            timeout=config["timeouts"]["main_window_sec"],
        )

        print("✓ Login successful.")

    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except (RuntimeError, Exception) as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
