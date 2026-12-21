#!/usr/bin/env python3
"""Run a program with the settings of an env file, and put the real secrets in only now, in memory.

    with_secrets.py <env file> -- <program> [arguments]

The env file holds one NAME=value per line and no secret. A value that starts with `secret:` says where the secret is:

    secret:file:PATH     the contents of PATH. Keep the file outside every repo and readable only by you (chmod 600)
    secret:env:NAME      the variable NAME of the environment this script was started in
    secret:ANYTHING      handed to your password manager: SECRETS_COMMAND in the same file, with {ref} replaced,
                         for example SECRETS_COMMAND=pass show {ref}

A value or path that starts with ~/ starts in your home folder. An error names the setting, never a value. Exit 2: the call or
the file is wrong, or a secret cannot be read. Standard library only.
"""
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path


class Fail(Exception):
    pass


def settings(path):
    found = {}
    for number, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.partition("=")
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or name in found:
            raise Fail(f"{path}, line {number}: not NAME=value, or the name is there twice")
        found[name] = value
    return found


def read(name, ref, command):
    if ref.startswith("file:"):
        path = Path(ref[5:]).expanduser()
        try:
            if path.stat().st_mode & 0o077:
                raise Fail(f"{name}: other users can read {path}. Run chmod 600 on it")
            value = path.read_text()
        except (OSError, UnicodeDecodeError) as e:
            raise Fail(f"{name}: cannot read {path} ({type(e).__name__})") from None
    elif ref.startswith("env:"):
        value = os.environ.get(ref[4:], "")
    else:
        if "{ref}" not in command:
            raise Fail(f"{name}: needs SECRETS_COMMAND with {{ref}} in the env file")
        argv = [part.replace("{ref}", ref) for part in shlex.split(command)]
        try:
            done = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError) as e:
            raise Fail(f"{name}: SECRETS_COMMAND did not run ({type(e).__name__})") from None
        if done.returncode:
            raise Fail(f"{name}: SECRETS_COMMAND ended with exit {done.returncode}")
        value = done.stdout
    value = value.strip()
    if not value:
        raise Fail(f"{name}: the secret is empty")
    return value


def resolve(found):
    command = found.pop("SECRETS_COMMAND", "")
    return {name: read(name, value[7:], command) if value.startswith("secret:")
            else os.path.expanduser(value) if value.startswith("~/") else value for name, value in found.items()}


def main(argv):
    if len(argv) < 3 or argv[1] != "--":
        print(__doc__, file=sys.stderr)
        return 2
    try:
        env = {**os.environ, **resolve(settings(argv[0]))}
        os.execvpe(argv[2], argv[2:], env)   # replaces this process, so a stop signal reaches the program itself
    except (Fail, OSError, ValueError) as e:
        print(f"with_secrets: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
