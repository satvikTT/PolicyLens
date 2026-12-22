"""Start the local PolicyLens workbench."""

import argparse
import os
import threading
import time
import webbrowser
from urllib.request import urlopen

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"


def launch(url):
    for _ in range(100):
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.4)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--port", type=int, default=8765)
    args.add_argument(
        "--demo", action="store_true", help="Enable synthetic clearance levels"
    )
    args.add_argument("--no-browser", action="store_true")
    opts = args.parse_args()

    # Both launchers use this entry point. Complete setup before starting
    # the browser timer, since the first download can take over a minute.
    from restore_sources import restore

    print(
        "Checking local sources. Missing PDFs will download from the publishers.",
        flush=True,
    )
    restore()
    print(
        "Loading the local search index. The first start may take a minute.", flush=True
    )
    import uvicorn

    from server import create

    addr = f"http://127.0.0.1:{opts.port}/"
    print("Open", addr, "  |  Stop with Ctrl+C", flush=True)
    if not opts.no_browser:
        threading.Thread(target=launch, args=(addr,), daemon=True).start()
    uvicorn.run(create(opts.demo), host="127.0.0.1", port=opts.port, access_log=False)
