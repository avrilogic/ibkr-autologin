"""Reusable login sequence shared by single-shot mode and the service monitor."""

import logging

logger = logging.getLogger(__name__)

# Window title patterns — centralised here so service.py and main.py stay in sync.
PATTERN_LOGIN = r".*Login.*|.*IB Gateway.*|.*Anmelden.*"
PATTERN_TOTP  = r".*Second Factor.*|.*Security Code.*|.*Two.?Factor.*|.*Sicherheitscode.*|.*Zwei.?Faktor.*"
PATTERN_MAIN  = r".*Interactive Brokers.*|.*Trader Workstation.*|.*IB Gateway.*"


def run_login_flow(config: dict, creds: dict) -> bool:
    """Execute the full login sequence (login → TOTP → main window).

    Returns True on success, False on any failure so callers can decide whether
    to retry or restart the process.
    """
    from src.automator import fill_login, fill_totp
    from src.totp import get_valid_token
    from src.window_finder import WindowNotFoundError, wait_for_window

    t = config["timeouts"]
    try:
        login_handle = wait_for_window(PATTERN_LOGIN, timeout=t["login_window_sec"])
        fill_login(login_handle, creds["username"], creds["password"])

        totp_handle = wait_for_window(PATTERN_TOTP, timeout=t["totp_window_sec"])
        token = get_valid_token(creds["totp_secret"], min_remaining_sec=t["totp_min_remaining_sec"])
        fill_totp(totp_handle, token)

        wait_for_window(PATTERN_MAIN, timeout=t["main_window_sec"])
        logger.info("Login flow completed successfully.")
        return True

    except WindowNotFoundError as exc:
        logger.error("Login flow failed: %s", exc)
        return False
    except Exception as exc:  # noqa: BLE001
        logger.error("Login flow error: %s", exc)
        return False
