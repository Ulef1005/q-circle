"""q-circle's settings, read once from `q-circle.toml` at the repo root.

Every script that needs a path, the owner's GitHub account or a secret reader imports this module instead of
writing them in. Copy `q-circle.toml.example` to `q-circle.toml` and fill it in; every key has a default, so a
missing file or key still works on a plain set-up (your q-circle repo beside your app repos in one folder).
`Q_CIRCLE_CONFIG` points at another file (tests use it). A broken settings file stops every script with a message;
only the two hooks go on with the defaults (they set Q_CIRCLE_DEFAULTS), so a typo never switches a guard off.

    python3 scripts/loopconfig.py        prints the settings in effect
"""
import os
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent          # the checkout this copy runs from (scripts/ lives at its root)


def main_checkout(repo):
    """The main checkout of `repo`. A git worktree has a `.git` file that points into it; q-circle.toml is not in git,
    so it exists only there."""
    try:
        gitdir = Path((repo / ".git").read_text().removeprefix("gitdir:").strip())
    except OSError:   # .git is a folder (the main checkout) or missing
        return repo
    gitdir = gitdir if gitdir.is_absolute() else (repo / gitdir).resolve()
    if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
        return gitdir.parent.parent.parent
    return repo


MAIN = main_checkout(REPO)
CONFIG = Path(os.environ.get("Q_CIRCLE_CONFIG") or MAIN / "q-circle.toml")

DEFAULTS = {
    "owner": {"name": "the owner", "github": ""},
    "repo": {"name": MAIN.name},
    "paths": {"workspace": str(MAIN.parent), "worktrees": "{workspace}/_worktrees",
              "reviews": "{workspace}/_reviews", "state": "{workspace}/_q-circle-state"},
    "secrets": {"command": []},
}


def _load():
    data = {k: dict(v) for k, v in DEFAULTS.items()}
    if CONFIG.exists() and not os.environ.get("Q_CIRCLE_DEFAULTS"):
        try:
            user = tomllib.loads(CONFIG.read_text())
        except (OSError, ValueError) as e:   # ValueError: bad TOML or not UTF-8
            sys.exit(f"loopconfig: cannot read {CONFIG}: {e}")
        for section, values in user.items():
            if not isinstance(values, dict):
                sys.exit(f"loopconfig: {CONFIG}: `{section}` must be a [{section}] table")
            for k, v in values.items():
                want = list if (section, k) == ("secrets", "command") else str
                if section in DEFAULTS and (not isinstance(v, want) or (want is list and not all(isinstance(x, str) for x in v))):
                    sys.exit(f"loopconfig: {CONFIG}: {section}.{k} must be a {'list of strings' if want is list else 'string'}")
            data.setdefault(section, {}).update(values)
    ws = os.path.expanduser(data["paths"]["workspace"])
    for k, v in data["paths"].items():
        data["paths"][k] = os.path.expanduser(str(v).replace("{workspace}", ws))
    return data


SETTINGS = _load()
OWNER = SETTINGS["owner"]["name"]                       # how messages name the person who decides ("the owner")
GITHUB_OWNER = SETTINGS["owner"]["github"]              # the GitHub account or organisation of the app repos
REPO_NAME = SETTINGS["repo"]["name"]                    # this repo's name in the registry and the roster
WORKSPACE = Path(SETTINGS["paths"]["workspace"])        # the folder holding this repo and the app repos
WORKTREES = Path(SETTINGS["paths"]["worktrees"])        # session and task worktrees
REVIEWS = Path(SETTINGS["paths"]["reviews"])            # review reports
STATE = Path(SETTINGS["paths"]["state"])                # locks and logs that never go into a repo
SECRET_COMMAND = list(SETTINGS["secrets"]["command"])   # e.g. ["op", "read", "{ref}"]; see scripts/secret.py


def repo_path(name):
    """A bare repo name means <workspace>/<name>; a path stays a path."""
    p = Path(os.path.expanduser(str(name)))
    return p if p.is_absolute() or p.exists() else WORKSPACE / str(name)


if __name__ == "__main__":
    print(f"config: {CONFIG}{'' if CONFIG.exists() else ' (missing: defaults in use)'}")
    for section, values in SETTINGS.items():
        for k, v in values.items():
            print(f"{section}.{k} = {v!r}")
