"""Run from the checkout with its virtual environment; exit 0 after a clean, signal-initiated shutdown.

uvicorn (since 0.29) sends itself the stop signal again after a clean shutdown, so the process ends "killed by signal". A program
that starts the app can report that as a failure. uvicorn's second signal reaches the handlers installed before it started, so a
handler here turns it into a normal return. A crash still exits non-zero, and SIGKILL still ends the process by signal, so
Restart=on-failure keeps working.
"""
import os
import signal
import sys

import uvicorn

STARTUP_FAILURE = 3  # uvicorn's own exit code when the server never started


def main() -> int:
    server = uvicorn.Server(uvicorn.Config("__APP_PKG__.app:app", host=os.environ.get("APP_HOST") or "127.0.0.1",
                                           port=int(os.environ.get("APP_PORT") or "9100")))
    # Until uvicorn installs its own handlers, a stop signal asks the server to exit instead of being lost; after the
    # shutdown, uvicorn's re-raise lands here too and is absorbed. One process, no workers: the units set none.
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: setattr(server, "should_exit", True))
    server.run()
    return 0 if server.started else STARTUP_FAILURE


if __name__ == "__main__":
    sys.exit(main())
