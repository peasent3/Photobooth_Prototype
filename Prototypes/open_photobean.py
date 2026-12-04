import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:5000/"


def ready():
    try:
        with urlopen(URL, timeout=2) as response:
            page = response.read(4096)
    except (URLError, TimeoutError):
        return False
    if b"Still Motion Archives Photobooth" not in page:
        raise RuntimeError("Another site is using port 5000.")
    return True


def main():
    if not ready():
        server = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT,
                                  creationflags=subprocess.CREATE_NEW_CONSOLE)
        deadline = time.monotonic() + 60
        while not ready():
            if server.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("Photo Bean did not start. Check its server window.")
            time.sleep(0.5)
    webbrowser.open(URL)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        input(f"{error}\nPress Enter to close.")
