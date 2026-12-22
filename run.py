"""Start the app:  python run.py"""
from __future__ import annotations

import sys
import threading
import webbrowser

if sys.version_info < (3, 8):
    sys.exit("Overlap needs Python 3.8 or newer. Download it from python.org.")

from server import create_server


def main() -> None:
    for port in range(8000, 8020):
        try:
            server = create_server(port)
            break
        except OSError:
            continue
    else:
        sys.exit("Ports 8000-8019 are all busy. Close other servers and try again.")

    url = f"http://127.0.0.1:{port}"
    print(f"\n  Overlap is running at  {url}\n  Press Ctrl+C to stop.\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
