# IBKR Auto-Login

Automatically launches Interactive Brokers TWS or IB Gateway, fills in username,
password, and TOTP, and waits for the main trading window — hands-free.

---

## Requirements

- Python 3.11+
- [UV](https://github.com/astral-sh/uv) (`pip install uv` or see uv docs)
- Interactive Brokers TWS or IB Gateway installed locally
- A software TOTP authenticator already configured on your IBKR account

**Windows only:** `pywinauto` (primary automation backend).  
**Linux / macOS:** `pyautogui` + `xdotool` (Linux) or `pygetwindow` (macOS) are used as fallbacks.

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

### 1. Configure the TWS binary path

Edit `config.toml` and set the path to your TWS or IB Gateway executable:

| Platform | TWS path | IB Gateway path |
|----------|----------|-----------------|
| Windows  | `C:\Jts\tws.exe` | `C:\IB Gateway\ibgateway.exe` |
| Linux    | `~/Jts/tws` | `~/ibgateway` |
| macOS    | `/Applications/Trader Workstation.app/Contents/MacOS/tws` | `/Applications/IB Gateway.app/Contents/MacOS/ibgateway` |

Also set `[login] username` to your IBKR username.

### 2. Store credentials in the OS keychain

```bash
uv run python main.py --setup
```

The wizard will prompt for:
- Your IBKR username
- Your IBKR password
- Your TOTP Base32 secret (see note below)

Credentials are saved to the OS keychain (Windows Credential Manager /
macOS Keychain / libsecret on Linux). They are **never** written to disk in
plain text.

> **Important — TOTP Base32 secret vs. 6-digit code**
>
> The wizard asks for the *Base32 seed* (looks like `JBSWY3DPEHPK3PXP`), not the
> 6-digit code you type at login. To find it:
> 1. Log in to [IBKR Account Management](https://www.interactivebrokers.com)
> 2. Go to **Security → Two-Factor Authentication**
> 3. Click **Show key** next to your authenticator entry
> 4. Copy the alphanumeric string (spaces are fine; the wizard strips them)

---

## Usage

### Run auto-login

```bash
uv run python main.py
```

With verbose logging:

```bash
uv run python main.py --verbose
```

### Re-run setup

```bash
uv run python main.py --setup
```

---

## Configuration reference (`config.toml`)

```toml
[tws]
path = ""          # Full path to TWS or IB Gateway binary
mode = "gateway"   # "tws" or "gateway"
port = 4001        # TWS = 7497, Gateway = 4001

[login]
username = ""      # IBKR username

[timeouts]
process_start_sec = 30    # Seconds to wait for the Java process to appear
login_window_sec  = 60    # Seconds to wait for the login window
totp_window_sec   = 30    # Seconds to wait for the TOTP prompt
main_window_sec   = 60    # Seconds to wait for the main trading window
totp_min_remaining_sec = 5  # If fewer seconds left in TOTP window, wait for next
```

---

## Security notes

- Passwords and TOTP secrets are stored in the OS keychain — never in plain text.
- Passwords are zeroed from memory immediately after the login form is submitted.
- Nothing sensitive is ever written to logs (even at DEBUG level).

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `TWS binary not found` | Set `[tws] path` in `config.toml` or re-run `--setup` |
| `Missing credentials` | Run `--setup` |
| `No window matching '.*Login.*'` | Increase `login_window_sec`; check TWS starts correctly manually |
| TOTP rejected | Verify system clock is accurate (NTP); ensure you copied the Base32 *key* not the 6-digit code |
| `pywinauto` errors on Windows | Run the terminal as the same user that owns the TWS process; avoid running as Administrator unless TWS also runs as Administrator |
