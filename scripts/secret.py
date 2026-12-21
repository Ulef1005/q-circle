#!/usr/bin/env python3
"""Read a secret by reference, for the scripts that need a key (the GitHub App's key, a provider's API key).

    secret.py read <ref>      the value on stdout, nothing else

A reference takes one of three forms:

    env:NAME          the environment variable NAME
    file:PATH         the contents of PATH (~ allowed); keep the file outside every repo, mode 0600
    anything else     handed to your password manager through `[secrets] command` in q-circle.toml,
                      with {ref} replaced, e.g. command = ["op", "read", "{ref}"] for a password manager's CLI or
                      ["pass", "show", "{ref}"] for pass

The value is never logged, written to disk or put on a command line by this script; errors name the reference,
never a value. An empty value counts as an error. Exit codes: 0 read, 1 not readable, 2 usage.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loopconfig  # noqa: E402


class SecretError(Exception):
    pass


def read(ref, command=None):
    """The value of `ref` (see the module doc). Raises SecretError, whose text names the reference only."""
    ref = ref.strip()
    if not ref:
        raise SecretError("empty secret reference")
    if ref.startswith("env:"):
        value = os.environ.get(ref[4:], "")
    elif ref.startswith("file:"):
        path = Path(os.path.expanduser(ref[5:]))
        try:
            value = path.read_text()
        except OSError as e:
            raise SecretError(f"cannot read {ref}: {e.strerror}") from None
    else:
        cmd = loopconfig.SECRET_COMMAND if command is None else command
        if not cmd:
            raise SecretError(f"{ref}: no [secrets] command in q-circle.toml; use env:NAME or file:PATH, "
                              "or set a password-manager command")
        argv = [part.replace("{ref}", ref) for part in cmd]
        if argv == list(cmd):
            argv.append(ref)
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=90)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise SecretError(f"{ref}: the secrets command failed to run ({type(e).__name__})") from None
        if p.returncode != 0:
            raise SecretError(f"{ref}: the secrets command exited {p.returncode}")
        value = p.stdout
    value = value.strip()
    if not value:
        raise SecretError(f"{ref}: empty value")
    return value


def main(argv):
    if len(argv) != 2 or argv[0] != "read":
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        print("usage: secret.py read <ref>", file=sys.stderr)
        return 2
    try:
        sys.stdout.write(read(argv[1]))
    except SecretError as e:
        print(f"secret.py: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
