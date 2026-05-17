"""Diagnostic: print any new window titles as they appear. Run alongside TWS."""

import sys
import time

from pywinauto import Desktop


def _titles() -> set[str]:
    d = Desktop(backend="uia")
    result = set()
    for w in d.windows():
        try:
            t = w.window_text()
            if t:
                result.add(t)
        except Exception:
            pass
    return result


def main() -> None:
    print("Watching for new windows — press Ctrl+C to stop.\n")
    seen = _titles()
    while True:
        current = _titles()
        for title in sorted(current - seen):
            print(f"[NEW]  {title!r}")
        for title in sorted(seen - current):
            print(f"[GONE] {title!r}")
        seen = current
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
