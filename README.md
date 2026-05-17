# IBKR Auto-Login

Automatically launches Interactive Brokers TWS or IB Gateway, fills in username,
password, and TOTP, and waits for the main trading window — hands-free.

Supports two modes:

- **One-shot** — log in once and exit.
- **Service** — run continuously, restart TWS on crash, and re-login whenever the
  session expires or the login dialog reappears.

---

## Requirements

- Python 3.11+
- [UV](https://github.com/astral-sh/uv) (`pip install uv` or see the UV docs)
- Interactive Brokers TWS or IB Gateway installed locally
- A software TOTP authenticator already configured on your IBKR account

**Windows:** keyboard automation via `pyautogui` (TWS is a Java Swing app whose
controls are not accessible via UIA or Win32, so field navigation uses Tab + Enter).  
**Linux:** same approach + `xdotool` for window detection.  
**macOS:** same approach + `pygetwindow` for window detection.

---

## Installation

```bash
# Clone or download the project
cd ibkr-autologin

# Create a virtual environment and install all dependencies
uv sync
```

---

## First-time Setup

Run the interactive wizard — it handles everything in one go:

```bash
uv run ibkr-autologin --setup
```

The wizard will:

1. Prompt for your IBKR username and password.
2. Walk you through obtaining the TOTP Base32 secret (see note below).
3. Validate the secret by generating a probe token.
4. Save credentials securely to the OS keychain.
5. Write your username automatically to `config.toml`.
6. Optionally write the TWS binary path to `config.toml`.

> **Important — TOTP Base32 secret vs. 6-digit code**
>
> The wizard asks for the *Base32 seed* (looks like `JBSWY3DPEHPK3PXP`), **not**
> the 6-digit code you type at login.  To find it:
> 1. Log in to [IBKR Account Management](https://www.interactivebrokers.com)
> 2. Go to **Security → Two-Factor Authentication**
> 3. Click **Show key** next to your authenticator entry
> 4. Copy the alphanumeric string (spaces are fine — the wizard strips them)

Credentials are stored in the OS keychain (Windows Credential Manager / macOS
Keychain / libsecret on Linux) and are **never** written to disk in plain text.

---

## Configuration (`config.toml`)

After running `--setup` only the `[tws]` section typically needs manual attention
if you skipped the binary path prompt.

```toml
[tws]
path = 'C:\Jts\tws.exe'   # use single quotes on Windows — backslashes are literal
mode = "tws"               # "tws" or "gateway"
port = 4001                # TWS = 7497, Gateway = 4001

[login]
username = ""              # written automatically by --setup

[timeouts]
process_start_sec = 30     # wait for tws.exe to appear in process list
login_window_sec  = 60     # wait for the login dialog
totp_window_sec   = 30     # wait for the TOTP / Second Factor dialog
main_window_sec   = 60     # wait for the main trading window
totp_min_remaining_sec = 5 # sleep until next TOTP window if fewer seconds remain

[service]
check_interval_sec = 30    # how often the service monitor polls (seconds)
stale_timeout_sec  = 300   # restart TWS if the main window is absent for this long
```

### Platform-specific TWS binary paths

| Platform | TWS | IB Gateway |
|----------|-----|------------|
| Windows  | `C:\Jts\tws.exe` | `C:\IB Gateway\ibgateway.exe` |
| Linux    | `~/Jts/tws` | `~/ibgateway` |
| macOS    | `/Applications/Trader Workstation.app/Contents/MacOS/tws` | `/Applications/IB Gateway.app/Contents/MacOS/ibgateway` |

> **Windows path tip:** always use single quotes in `config.toml` for Windows
> paths (`path = 'C:\Jts\tws.exe'`). Double-quoted TOML strings treat `\` as an
> escape character and will cause a parse error.

---

## Usage

### One-shot login

Start TWS (if not already running) and log in once, then exit:

```bash
uv run ibkr-autologin
```

### Service mode

Run as a persistent watchdog — keeps TWS alive and re-logs in automatically:

```bash
uv run ibkr-autologin --service
```

The service monitor polls every `check_interval_sec` seconds and handles four
situations:

| Situation | Action |
|-----------|--------|
| `tws.exe` not running | Start TWS, run full login flow |
| Main trading window visible | All good — reset stale timer |
| Login dialog appeared (session expired) | Run login flow once; if it fails → kill + restart |
| Running, but main window absent ≥ `stale_timeout_sec` | Kill + restart |

Stop the service with **Ctrl+C**.

### Verbose logging

Add `--verbose` to any command to enable DEBUG-level output:

```bash
uv run ibkr-autologin --verbose
uv run ibkr-autologin --service --verbose
```

### Re-run setup

```bash
uv run ibkr-autologin --setup
```

---

## Project structure

```
ibkr-autologin/
├── main.py                 # CLI entry-point (--setup / --service / one-shot)
├── config.toml             # User configuration
├── src/
│   ├── credentials.py      # OS keychain load/save via keyring
│   ├── totp.py             # TOTP generation with timing safety
│   ├── launcher.py         # Start tws.exe; detect running process by name
│   ├── window_finder.py    # Poll / instant-check for windows by title pattern
│   ├── automator.py        # Keyboard automation for the Java Swing login form
│   ├── login_flow.py       # Full login sequence (shared by one-shot and service)
│   ├── service.py          # ServiceMonitor — persistent watchdog loop
│   └── setup_wizard.py     # Interactive first-run wizard
└── watch_windows.py        # Diagnostic: prints new/closed window titles live
```

---

## Security notes

- Passwords and TOTP secrets are stored in the OS keychain — never in plain text.
- Passwords are zeroed from memory with `ctypes.memset` immediately after the login
  form is submitted.
- Nothing sensitive is ever written to logs, even at `DEBUG` level.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `TOMLDecodeError: Unescaped '\'` | Use single quotes for Windows paths in `config.toml`: `path = 'C:\Jts\tws.exe'` |
| `TWS binary not found` | Set `[tws] path` in `config.toml` or re-run `--setup` |
| `Missing credentials` | Run `--setup` |
| `No window matching '.*Login.*'` | Run `uv run python watch_windows.py` alongside TWS to see the actual window title and add it to the pattern in `src/login_flow.py` |
| TOTP dialog not found | Same as above — check the actual window title with `watch_windows.py` |
| TOTP rejected | Verify system clock is accurate (NTP sync); ensure you copied the Base32 *key*, not the 6-digit code |
| TWS fields filled incorrectly | Make sure no other window steals focus between `Login form submitted` and form entry; close other popups |
| `pywinauto` / focus errors on Windows | Run the terminal as the same user that owns the TWS process; avoid mismatched Administrator/user elevation levels |
| Service restarts too aggressively | Increase `stale_timeout_sec` in `config.toml` (e.g. `600` if TWS takes a long time to load market data) |

---

## License

MIT License — see [LICENSE](LICENSE).

Copyright (c) 2026 Jean Jacques Avril
