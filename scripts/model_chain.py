"""The shared model chain of scripts/reviewer-chain.py and scripts/coder-chain.py.

The chains (which model, which provider, which order, which model family) are DATA in scripts/model-chains.toml, not
code: change a model or the order by editing that file and the next call picks it up. This module reads and checks the
file and applies the skip rules both scripts share:

  * `--author <family>`: a step whose model family wrote the code is skipped, so a model never reviews its own work;
  * `enabled = false` switches a step off.

What stays in the scripts: how a step is run (review: read-only copy of the changed tree; draft: no tools, diff checked
before it is used) and the exit codes. A new RUNNER (a new kind of provider) needs code there; a new model or a new
order does not.
"""
import os
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import secret  # noqa: E402

RUNNERS = ("opencode", "claude")   # the kinds of provider the scripts can run (claude: headless claude -p; on a ROUTES endpoint for routed models)
# Anthropic-compatible endpoints the `claude` runner can call for a model id `<provider>/...`: provider ->
# (base URL, number of id parts after the provider).
ROUTES = {"openrouter": ("https://openrouter.ai/api", 2)}
OPENROUTER_BASE = ROUTES["openrouter"][0]
EFFORTS = ("low", "medium", "high", "xhigh", "max")


def _route(model):
    """(provider, model id for the endpoint, effort or None) for a routed id, else None. `openrouter/<vendor>/<model>`;
    a `#<effort>` suffix becomes `--effort`, any other suffix makes the id invalid."""
    base, sep, variant = (model or "").partition("#")
    parts = base.split("/")
    if parts[0] not in ROUTES or len(parts) != ROUTES[parts[0]][1] + 1 or not all(x and x.strip() == x for x in parts[1:]):
        return None
    if sep and variant not in EFFORTS:   # a bare trailing `#` is a typo, not "no effort"
        return None
    return parts[0], "/".join(parts[1:]), variant or None


def is_routed(model):
    return _route(model) is not None


def is_openrouter(model):
    r = _route(model)
    return r is not None and r[0] == "openrouter"


def claude_routed(model, key, cwd=None):
    """Arguments and environment for `claude -p` on a ROUTES model. `--bare` skips hooks, plugins, CLAUDE.md discovery,
    auto-memory and the keychain, and takes the key only from ANTHROPIC_API_KEY; `--setting-sources ""` loads no
    settings file at all: a project `.claude/settings.json` in the run directory could otherwise set ANTHROPIC_BASE_URL
    and send the key elsewhere. No MCP server, no session saved. The environment drops every ANTHROPIC_,
    CLAUDE_CODE_ and OPENROUTER_ variable of the caller, sets PWD to `cwd` and turns telemetry and other non-essential
    traffic off, so the key goes to the provider only. `key`: key_env()'s {variable: value}."""
    r = _route(model)
    if r is None:
        raise ConfigError(f"not a routed model id ({', '.join(f'{p}/...' for p in ROUTES)}): {model!r}")
    provider, mid, effort = r
    value = key.get(KEY_ENV[provider]) if key else None
    if not value:
        raise SecretError(f"no {provider} key for {model}: the chain step needs `key`")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_CODE_", "OPENROUTER_"))}
    env.update(ANTHROPIC_BASE_URL=ROUTES[provider][0], ANTHROPIC_API_KEY=value, DISABLE_TELEMETRY="1",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1")
    if cwd is not None:
        env["PWD"] = str(cwd)
    args = ["--bare", "--model", mid, *(["--effort", effort] if effort else []), "--setting-sources", "",
            "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"]
    return args, env


FAMILY_OF_VENDOR = {"tencent": "tencent", "google": "gemini", "deepseek": "deepseek", "openai": "gpt", "anthropic": "claude", "amazon": "amazon"}
FAMILIES = ("gemini", "deepseek", "claude", "gpt", "tencent", "amazon")
KEY_ENV = {"openrouter": "OPENROUTER_API_KEY"}   # providers whose key a step may name, and the variable opencode reads
SCHEMA = 1


class ConfigError(Exception):
    """The chains file is unreadable or wrong; the message says what and where."""


SecretError = secret.SecretError   # a step names a key that cannot be read; the message names the reference, never a value


@dataclass(frozen=True)
class Step:
    name: str
    runner: str
    model: str
    family: str = ""
    flags: tuple = ()
    key: str = ""                              # secret reference of the provider key this step runs with


@dataclass
class Chain:
    steps: list
    path: Path | None = None


def config_path():
    """$MODEL_CHAINS, else the model-chains.toml beside this module."""
    env = os.environ.get("MODEL_CHAINS")
    return Path(env).expanduser() if env else HERE / "model-chains.toml"


def _is_reference(key):
    """A secret reference (env:NAME, file:PATH or a password manager's path), never a key itself."""
    return isinstance(key, str) and (key.startswith(("env:", "file:")) or ("/" in key and key.strip() == key and " " not in key))


def _step(raw, chain, i):
    where = f"[[{chain}]] #{i + 1}"
    if not isinstance(raw, dict):
        raise ConfigError(f"{where}: not a table")
    for key in ("name", "runner", "model"):
        if not isinstance(raw.get(key), str) or not raw[key].strip():
            raise ConfigError(f"{where}: `{key}` is missing")
    if raw["runner"] not in RUNNERS:
        raise ConfigError(f"{where} ({raw['name']}): runner `{raw['runner']}` is not one of {', '.join(RUNNERS)}")
    fam = raw.get("family", "")
    if fam not in FAMILIES:
        raise ConfigError(f"{where} ({raw['name']}): family `{fam}` is not one of {', '.join(FAMILIES)}")
    flags = raw.get("flags", [])
    if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
        raise ConfigError(f"{where} ({raw['name']}): `flags` must be a list of strings")
    key = raw.get("key", "")
    if "key" in raw:
        if not _is_reference(key):
            raise ConfigError(f"{where} ({raw['name']}): `key` must be a reference such as env:NAME or file:PATH, never a key itself")
        if raw["runner"] == "claude" and not is_routed(raw["model"]):
            raise ConfigError(f"{where} ({raw['name']}): a keyed claude step needs an openrouter/<vendor>/<model> id")
        prov = raw["model"].split("/", 1)[0]
        if prov not in KEY_ENV:
            raise ConfigError(f"{where} ({raw['name']}): `key` works only for an opencode or claude step of {', '.join(KEY_ENV)}")
    return Step(raw["name"], raw["runner"], raw["model"], fam, tuple(flags), key)


def load(chain, path=None):
    """The checked Chain `chain` ("review" or "draft"). Steps with enabled = false are left out."""
    p = Path(path) if path else config_path()
    try:
        data = tomllib.loads(p.read_text())
    except OSError as e:
        raise ConfigError(f"{p}: cannot read ({e})")
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{p}: not valid TOML ({e})")
    if data.get("version") != SCHEMA:
        raise ConfigError(f"{p}: version {data.get('version')!r}, this script reads version {SCHEMA}: update the script")
    raw_steps = data.get(chain)
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ConfigError(f"{p}: no [[{chain}]] steps")
    steps, names = [], set()
    for i, raw in enumerate(raw_steps):
        st = _step(raw, chain, i)
        if st.name in names:
            raise ConfigError(f"[[{chain}]]: two steps are called `{st.name}`")
        names.add(st.name)
        if raw.get("enabled", True) is not False:
            steps.append(st)
    if not steps:
        raise ConfigError(f"[[{chain}]]: every step is switched off")
    return Chain(steps, p)


def key_env(chain_name, model, path=None, read=None, runner=None):
    """The environment a run of `model` needs: {variable: key}, or {} when the chain names no key for its provider.
    The key is the one of the chain's step with that model, else of its first step with the same provider, so a
    model named with --model runs on the same role's key. `runner`: only steps of that runner count, so a key the chain
    gives a claude step never reaches an opencode run. Read through secret.read, never printed."""
    provider, slash, rest = (model or "").partition("/")
    if provider not in KEY_ENV or not slash or not rest.split("#", 1)[0]:   # a bare provider name is no model
        return {}
    steps = [s for s in load(chain_name, path).steps
             if s.key and s.model.split("/", 1)[0] == provider and (runner is None or s.runner == runner)]
    if not steps:
        return {}
    ref = next((s for s in steps if s.model == model), None) or next(
        (s for s in steps if s.model.split("#", 1)[0] == model.split("#", 1)[0]), steps[0])
    return {KEY_ENV[provider]: (read or secret.read)(ref.key)}


def project_config(start, ignore=()):
    """The first OpenCode project setting from `start` upwards (below the home directory), or None. Such a file can
    widen an agent's permissions or send a provider's requests elsewhere, so a run that carries a key refuses it.
    `ignore`: paths the calling script wrote itself."""
    start, home = Path(start).resolve(), Path.home().resolve()
    for d in (start, *start.parents):
        if d == home:
            break
        for name in ("opencode.json", "opencode.jsonc", ".opencode"):
            f = d / name
            if not (f.exists() or f.is_symlink()):
                continue
            if f.is_dir() and not f.is_symlink() and ignore:
                extra = [x for x in f.rglob("*") if not x.is_dir() and x not in {Path(i).resolve() for i in ignore}]
                if not extra:
                    continue
            return f
    return None


def without_author(steps, author):
    """(kept, dropped) after skipping the steps whose model family wrote the code."""
    if not author:
        return list(steps), []
    return [s for s in steps if s.family != author], [s for s in steps if s.family == author]
