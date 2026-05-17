"""Cross-platform polling for TWS/Gateway windows by title pattern."""

import logging
import re
import subprocess
import sys
import time

logger = logging.getLogger(__name__)


class WindowNotFoundError(Exception):
    """Raised when the target window does not appear within the allowed timeout."""


# ---------------------------------------------------------------------------
# Platform-specific finders
# ---------------------------------------------------------------------------

def _find_windows_win(pattern: str) -> list:
    """Return matching window handles on Windows via pywinauto."""
    from pywinauto.findwindows import find_windows  # type: ignore[import]

    return find_windows(title_re=pattern)


def _find_windows_linux(pattern: str) -> list[str]:
    """Return matching window IDs on Linux via xdotool."""
    result = subprocess.run(
        ["xdotool", "search", "--name", pattern],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip().splitlines() if result.returncode == 0 else []


def _find_windows_mac(pattern: str) -> list:
    """Return matching windows on macOS via pygetwindow."""
    import pygetwindow as gw  # type: ignore[import]

    regex = re.compile(pattern)
    return [w for w in gw.getAllWindows() if regex.search(w.title or "")]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def find_window_now(title_pattern: str) -> object | None:
    """Return the first window matching *title_pattern* right now, or None."""
    if sys.platform == "win32":
        _find = _find_windows_win
    elif sys.platform == "darwin":
        _find = _find_windows_mac
    else:
        _find = _find_windows_linux
    try:
        matches = _find(title_pattern)
        return matches[0] if matches else None
    except Exception:  # noqa: BLE001
        return None


def wait_for_window(title_pattern: str, timeout: int) -> object:
    """Poll every 2 s until a window matching *title_pattern* appears.

    Returns the first match (handle / ID / object depending on platform).
    Raises WindowNotFoundError if no window appears within *timeout* seconds.
    """
    if sys.platform == "win32":
        _find = _find_windows_win
    elif sys.platform == "darwin":
        _find = _find_windows_mac
    else:
        _find = _find_windows_linux

    logger.info("Waiting for window matching '%s' (timeout=%ds)…", title_pattern, timeout)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            matches = _find(title_pattern)
            if matches:
                logger.debug("Window found: %s", matches[0])
                return matches[0]
        except Exception as exc:  # noqa: BLE001
            logger.debug("Window search error (will retry): %s", exc)
        time.sleep(2)

    raise WindowNotFoundError(
        f"No window matching '{title_pattern}' appeared within {timeout} seconds."
    )
