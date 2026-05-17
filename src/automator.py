"""Fill TWS/Gateway login form fields and click buttons.

TWS/IB Gateway is a Java Swing application whose controls are not accessible via
UIA or the Win32 accessibility tree.  On Windows we therefore bring the window to
the foreground and drive it with raw keyboard input via pyautogui.  The same
approach is used on Linux and macOS.
"""

import ctypes
import logging
import random
import sys
import time
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _human_delay(lo: float = 0.1, hi: float = 0.3) -> None:
    time.sleep(random.uniform(lo, hi))


def _zero_string(s: str) -> None:
    """Best-effort overwrite of *s*'s internal buffer with null bytes."""
    try:
        buf = (ctypes.c_char * len(s)).from_address(
            id(s) + object.__basicsize__  # type: ignore[attr-defined]
        )
        ctypes.memset(buf, 0, len(s))
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Window focus
# ---------------------------------------------------------------------------

def _bring_to_front_win(handle: int) -> None:
    """Force the window identified by *handle* into the foreground on Windows."""
    import ctypes as _ct

    SW_RESTORE = 9
    _ct.windll.user32.ShowWindow(handle, SW_RESTORE)
    _ct.windll.user32.SetForegroundWindow(handle)
    time.sleep(0.4)  # let the window paint and accept input


def _bring_to_front_generic(handle: Any) -> None:
    """Best-effort focus for Linux/macOS (no-op if handle is not actionable)."""
    try:
        import pyautogui  # type: ignore[import]
        pyautogui.click()  # click current mouse position to assert focus
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------------------
# Core keyboard automation (platform-independent once the window is focused)
# ---------------------------------------------------------------------------

def _type_field(text: str, *, clear_first: bool = True) -> None:
    """Select-all, then type *text* into the currently focused field."""
    import pyautogui  # type: ignore[import]

    if clear_first:
        pyautogui.hotkey("ctrl", "a")
        _human_delay(0.05, 0.1)
    pyautogui.write(text, interval=0.05)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fill_login(window_handle: Any, username: str, password: str) -> None:
    """Type credentials into the login window and submit.

    Brings *window_handle* to the foreground, tabs through username → password →
    Login button, then zeros the password from memory.
    """
    import pyautogui  # type: ignore[import]

    try:
        if sys.platform == "win32":
            _bring_to_front_win(int(window_handle))
        else:
            _bring_to_front_generic(window_handle)

        _human_delay()

        # Username field — assumed to be focused first after the window opens.
        _type_field(username)
        _human_delay()

        # Move to password field.
        pyautogui.press("tab")
        _human_delay()

        _type_field(password, clear_first=True)
        _human_delay()

        # Press Enter directly from the password field — Java Swing login forms
        # treat Enter as form submission regardless of which button is focused.
        pyautogui.press("enter")
        logger.info("Login form submitted.")
        # Wait for TWS to contact IBKR servers before the TOTP dialog appears.
        time.sleep(3)

    finally:
        _zero_string(password)
        logger.debug("Password cleared from memory.")


def fill_totp(window_handle: Any, token: str) -> None:
    """Type *token* into the TOTP prompt and confirm."""
    import pyautogui  # type: ignore[import]

    if sys.platform == "win32":
        _bring_to_front_win(int(window_handle))
    else:
        _bring_to_front_generic(window_handle)

    _human_delay()
    _type_field(token)
    _human_delay()
    pyautogui.press("enter")
    logger.info("TOTP submitted.")
