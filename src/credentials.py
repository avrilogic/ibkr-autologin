"""Secure credential storage and retrieval via the OS keychain."""

import keyring

SERVICE_NAME = "ibkr_autologin"


class CredentialError(Exception):
    """Raised when a required credential is missing from the keychain."""


def _key(username: str, kind: str) -> str:
    return f"{username}:{kind}"


def load_all(username: str) -> dict[str, str]:
    """Return {'username', 'password', 'totp_secret'} from the OS keychain.

    Raises CredentialError if any value is absent.
    """
    password = keyring.get_password(SERVICE_NAME, _key(username, "password"))
    totp_secret = keyring.get_password(SERVICE_NAME, _key(username, "totp_secret"))

    missing = []
    if not password:
        missing.append("password")
    if not totp_secret:
        missing.append("totp_secret")

    if missing:
        raise CredentialError(
            f"Missing credentials for '{username}': {', '.join(missing)}. "
            "Run 'ibkr-autologin --setup' to store them securely."
        )

    return {"username": username, "password": password, "totp_secret": totp_secret}


def save_all(username: str, password: str, totp_secret: str) -> None:
    """Persist username, password, and TOTP secret to the OS keychain."""
    keyring.set_password(SERVICE_NAME, _key(username, "password"), password)
    keyring.set_password(SERVICE_NAME, _key(username, "totp_secret"), totp_secret)
