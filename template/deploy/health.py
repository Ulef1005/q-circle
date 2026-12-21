#!/usr/bin/env python3
"""Wait until the app on this computer answers /health with the version you expect.

    health.py <port> <version>      needs APP_TOKEN_HEALTH in the environment (deploy/with_secrets.py puts it there)

A service counts as started before it listens, so only this shows that the new version is running. Exit 1: it did not answer
in 20 seconds, or another version did. Standard library only.
"""
import json
import os
import sys
import time
import urllib.request

WAIT = float(os.environ.get("HEALTH_WAIT") or 20)


def ask(port, token):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/health", headers={"Authorization": f"Bearer {token}"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # never through a proxy: this is our own computer
    with opener.open(request, timeout=5) as answer:
        return json.load(answer)


def main(argv):
    token = os.environ.get("APP_TOKEN_HEALTH", "")
    if len(argv) != 2 or not argv[0].isdigit() or not token:
        print(__doc__, file=sys.stderr)
        return 2
    end, last = time.monotonic() + WAIT, "no answer"
    while True:
        try:
            health = ask(argv[0], token)
            if isinstance(health, dict) and health.get("status") == "ok" and health.get("version") == argv[1]:
                print(f"health ok, version {argv[1]}")
                return 0
            last = f"expected version {argv[1]}, got {health!r}"
        except (OSError, ValueError) as e:
            last = str(e)
        if time.monotonic() >= end:
            print(f"health check failed on port {argv[0]}: {last}", file=sys.stderr)
            return 1
        time.sleep(0.5)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
