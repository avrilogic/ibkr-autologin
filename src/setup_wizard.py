"""Interactive first-run setup wizard for IBKR Auto-Login."""

import getpass
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.toml"


def _prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def _write_config_value(key_prefix: str, new_value: str, *, literal: bool = False) -> None:
    """Replace the first config.toml line whose key starts with *key_prefix*.

    Uses single-quoted TOML literals when *literal* is True (safe for Windows
    paths with backslashes); otherwise uses double-quoted strings.
    """
    text = _CONFIG_PATH.read_text(encoding="utf-8")
    lines = text.splitlines()
    updated = []
    replaced = False
    for line in lines:
        stripped = line.strip()
        if not replaced and stripped.startswith(key_prefix) and "=" in stripped:
            indent = line[: len(line) - len(line.lstrip())]
            quote = "'" if literal else '"'
            updated.append(f"{indent}{key_prefix} = {quote}{new_value}{quote}")
            replaced = True
        else:
            updated.append(line)
    _CONFIG_PATH.write_text("\n".join(updated) + "\n", encoding="utf-8")


def run_setup() -> None:
    """Walk the user through credential setup and optional binary path configuration."""
    from src.credentials import save_all
    from src.totp import get_valid_token, verify_secret

    print("\n=== IBKR Auto-Login Setup ===\n")

    # Step 1 — username
    username = _prompt("IBKR Username")
    if not username:
        print("Error: username is required.", file=sys.stderr)
        sys.exit(1)

    # Step 2 — password (hidden)
    password = getpass.getpass("IBKR Password: ")
    if not password:
        print("Error: password is required.", file=sys.stderr)
        sys.exit(1)

    # Step 3 — TOTP instructions
    print(
        "\nTo get your TOTP secret:\n"
        "  1. Log in to IBKR Account Management at www.interactivebrokers.com\n"
        "  2. Go to Security → Two-Factor Authentication\n"
        "  3. Click 'Show key' next to your authenticator entry\n"
        "  4. Copy the Base32 secret (looks like JBSWY3DPEHPK3PXP, spaces are OK)\n"
        "  NOTE: This is the secret key, NOT the 6-digit code shown in your app.\n"
    )

    # Step 4 — TOTP secret
    raw_secret = input("TOTP Base32 Secret: ").strip()
    totp_secret = raw_secret.replace(" ", "").upper()
    if not totp_secret:
        print("Error: TOTP secret is required.", file=sys.stderr)
        sys.exit(1)

    # Step 5 — validate
    if not verify_secret(totp_secret):
        print(
            "Error: the TOTP secret appears invalid (could not generate a token). "
            "Make sure you copied the Base32 key, not the 6-digit code.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Step 6 — probe token
    token = get_valid_token(totp_secret)
    print(f"\nCurrent TOTP token: {token}")
    print("Compare this with what your authenticator app shows right now.")

    # Step 7 — confirm
    answer = input("Does this token match? (y/n): ").strip().lower()
    if answer != "y":
        print("Aborted — please double-check your TOTP secret and try again.", file=sys.stderr)
        sys.exit(1)

    # Step 8 — save to keychain
    save_all(username, password, totp_secret)

    # Step 9 — write username into config.toml
    _write_config_value("username", username)
    print("\n✓ Credentials saved securely to OS keychain.")
    print(f"✓ Username '{username}' written to config.toml.")

    # Step 10 — optional binary path
    binary = _prompt(
        "\nFull path to TWS or IB Gateway binary (leave blank to skip)",
        default="",
    )
    if binary:
        _write_config_value("path", binary, literal=True)
        print(f"✓ Binary path saved to config.toml: {binary}")

    print("\nSetup complete. Run 'ibkr-autologin' to start the auto-login flow.\n")
