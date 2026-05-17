"""Service monitor: keeps TWS/Gateway running and logged in continuously.

State machine
─────────────
  DEAD        → process not found                → start + full login flow
  LOGGING_IN  → login window visible             → run login flow once; on failure → kill + restart
  RUNNING     → main window visible              → happy path; reset stale timer
  STALE       → running, no window for too long  → kill + restart

The monitor polls every *check_interval_sec* seconds. It only kills the process
when it is certain something has gone wrong (stale timeout exceeded or login
flow failed after the login dialog appeared unexpectedly).
"""

import logging
import time
from typing import Any

import psutil

logger = logging.getLogger(__name__)

_DEFAULT_CHECK_INTERVAL = 30   # seconds between health checks
_DEFAULT_STALE_TIMEOUT  = 300  # seconds of missing main window before restart


class ServiceMonitor:
    """Watches TWS/Gateway and re-logs in whenever needed."""

    def __init__(self, config: dict, creds: dict) -> None:
        self._config = config
        self._creds  = creds

        svc = config.get("service", {})
        self._check_interval: int = svc.get("check_interval_sec", _DEFAULT_CHECK_INTERVAL)
        self._stale_timeout:  int = svc.get("stale_timeout_sec",  _DEFAULT_STALE_TIMEOUT)

        self._last_main_seen: float | None = None   # monotonic timestamp
        self._login_attempts: int = 0

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Block forever, polling TWS health every *check_interval_sec* seconds."""
        logger.info(
            "Service monitor started (check_interval=%ds, stale_timeout=%ds).",
            self._check_interval,
            self._stale_timeout,
        )
        while True:
            try:
                self._tick()
            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected error in service tick: %s", exc)
            time.sleep(self._check_interval)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        from src.launcher import _is_running
        from src.login_flow import PATTERN_LOGIN, PATTERN_MAIN, run_login_flow
        from src.window_finder import find_window_now

        mode = self._config["tws"]["mode"]

        # ── 1. Process alive? ──────────────────────────────────────────
        if not _is_running(mode):
            logger.warning("TWS/Gateway not running — starting and logging in.")
            self._last_main_seen = None
            self._login_attempts = 0
            self._start_and_login()
            return

        # ── 2. Main window visible? ────────────────────────────────────
        if find_window_now(PATTERN_MAIN):
            if self._last_main_seen is None:
                logger.info("Main window appeared — TWS is up.")
            self._last_main_seen = time.monotonic()
            self._login_attempts = 0
            logger.debug("Health check OK — main window visible.")
            return

        # ── 3. Login window visible (session expired / TWS restarted)? ─
        if find_window_now(PATTERN_LOGIN):
            self._login_attempts += 1
            logger.info(
                "Login dialog detected (attempt %d) — running login flow.",
                self._login_attempts,
            )
            success = run_login_flow(self._config, self._creds)
            if success:
                self._last_main_seen = time.monotonic()
                self._login_attempts = 0
            else:
                logger.warning("Login flow failed — killing TWS and restarting.")
                self._kill_tws()
                time.sleep(5)
                self._last_main_seen = None
                self._login_attempts = 0
                self._start_and_login()
            return

        # ── 4. Neither window visible ──────────────────────────────────
        if self._last_main_seen is None:
            # Process is alive but we've never seen the main window yet.
            # Could still be loading — wait for the next tick.
            logger.debug("TWS running but main window not yet visible — waiting.")
            return

        stale_for = time.monotonic() - self._last_main_seen
        logger.debug("Main window absent for %.0fs (timeout=%ds).", stale_for, self._stale_timeout)

        if stale_for >= self._stale_timeout:
            logger.warning(
                "TWS stale for %.0fs (threshold=%ds) — killing and restarting.",
                stale_for,
                self._stale_timeout,
            )
            self._kill_tws()
            time.sleep(5)
            self._last_main_seen = None
            self._login_attempts = 0
            self._start_and_login()

    def _start_and_login(self) -> None:
        """Launch TWS then run the full login flow. Logs errors but does not raise."""
        from src.launcher import ensure_running
        from src.login_flow import run_login_flow

        try:
            ensure_running(self._config)
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to start TWS: %s", exc)
            return

        success = run_login_flow(self._config, self._creds)
        if success:
            self._last_main_seen = time.monotonic()
        else:
            logger.error(
                "Login flow failed after launch. Will retry in %ds.",
                self._check_interval,
            )

    def _kill_tws(self) -> None:
        """Terminate all tws.exe / ibgateway.exe processes."""
        from src.launcher import _EXE_NAMES

        mode  = self._config["tws"]["mode"]
        names = {n.lower() for n in _EXE_NAMES.get(mode, [])}

        killed = 0
        for proc in psutil.process_iter(["name", "pid"]):
            try:
                if (proc.info["name"] or "").lower() in names:
                    logger.info("Killing %s (pid=%d).", proc.info["name"], proc.info["pid"])
                    proc.kill()
                    killed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if killed:
            # Give the OS time to fully release resources before relaunch.
            time.sleep(3)
        else:
            logger.debug("No TWS/Gateway process found to kill.")
