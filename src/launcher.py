"""Launch TWS or IB Gateway and wait for the process to appear."""

import logging
import subprocess
import time
from pathlib import Path
from typing import Any

import psutil

logger = logging.getLogger(__name__)

# Direct executable names used by the TWS installer on each platform.
_EXE_NAMES: dict[str, list[str]] = {
    "tws": ["tws.exe", "tws"],
    "gateway": ["ibgateway.exe", "ibgateway"],
}


def _is_running(mode: str) -> bool:
    """Return True if a TWS/Gateway process is already running."""
    targets = {n.lower() for n in _EXE_NAMES.get(mode, ["ibgateway.exe", "ibgateway"])}
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info["name"] or "").lower() in targets:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


def ensure_running(config: Any) -> None:
    """Start TWS/Gateway if it is not already running.

    After launching, waits up to *process_start_sec* for the process to appear.
    If TWS was already running the function returns immediately.

    Raises:
        FileNotFoundError: If the configured binary path does not exist.
        RuntimeError: If the process does not appear within the timeout.
    """
    mode: str = config["tws"]["mode"]
    timeout: int = config["timeouts"]["process_start_sec"]

    if _is_running(mode):
        logger.info("TWS/Gateway process already running — skipping launch.")
        return

    binary = config["tws"]["path"]
    if not binary:
        raise FileNotFoundError(
            "TWS binary path is not set. Edit config.toml → [tws] path = '...' "
            "or run '--setup' to configure it interactively."
        )
    binary_path = Path(binary).expanduser()
    if not binary_path.exists():
        raise FileNotFoundError(f"TWS binary not found: {binary_path}")

    logger.info("Starting %s: %s", mode, binary_path)
    proc = subprocess.Popen([str(binary_path)])

    # Primary check: the PID we just spawned is still alive.
    # Secondary check: the named executable appears (TWS may re-exec itself).
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        pid_alive = psutil.pid_exists(proc.pid)
        named_running = _is_running(mode)
        if pid_alive or named_running:
            logger.info("Process detected (pid=%d, named=%s).", proc.pid, named_running)
            return
        time.sleep(2)

    raise RuntimeError(
        f"TWS/Gateway process did not appear within {timeout} seconds. "
        "Check the binary path and try again."
    )
