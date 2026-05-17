"""TOTP token generation with timing safety."""

import time

import pyotp


def get_valid_token(secret: str, min_remaining_sec: int = 5) -> str:
    """Return a TOTP token that won't expire within *min_remaining_sec* seconds.

    If the current 30-second window has fewer than *min_remaining_sec* seconds
    left, this function sleeps until the next window opens before returning.
    """
    totp = pyotp.TOTP(secret)
    remaining = 30 - (int(time.time()) % 30)
    if remaining < min_remaining_sec:
        time.sleep(remaining + 1)
    return totp.now()


def verify_secret(secret: str) -> bool:
    """Return True if *secret* is a valid Base32 TOTP seed, False otherwise."""
    try:
        pyotp.TOTP(secret).now()
        return True
    except Exception:
        return False
