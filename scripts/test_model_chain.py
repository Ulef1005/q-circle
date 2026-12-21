"""Tests for scripts/model_chain.py and scripts/model-chains.toml: the chain is data, changing it needs no script change."""
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model_chain as mc  # noqa: E402

TOML = HERE / "fixtures" / "model-chains-test.toml"   # the shipped file changes freely; its own test is below
SHIPPED = HERE / "model-chains.toml"
MIN = "version = 1\n"


def step(name, runner="claude", model="m", family="claude", extra="", chain="review"):
    return f'[[{chain}]]\nname = "{name}"\nrunner = "{runner}"\nmodel = "{model}"\nfamily = "{family}"\n{extra}'


def write(tmp_path, body):
    p = tmp_path / "chains.toml"
    p.write_text(body)
    return p


def test_the_shipped_file_loads_for_both_chains():
    for chain in ("review", "draft"):
        assert mc.load(chain, SHIPPED).steps


def test_the_fixture_loads_for_both_chains():
    assert [s.model for s in mc.load("review", TOML).steps] == [
        "claude-haiku-5-5", "claude-sonnet-5-5", "openrouter/tencent/hy4", "openrouter/amazon/nova"]
    assert [s.model for s in mc.load("draft", TOML).steps] == [
        "openrouter/tencent/hy4", "openrouter/amazon/nova", "openrouter/tencent/hy4-flash"]
    assert mc.load("review", TOML).steps[0].flags == ("--effort", "max")


def test_the_shipped_review_chain_starts_with_claude_and_its_keyed_step_needs_a_reference():
    steps = mc.load("review", SHIPPED).steps
    assert steps[0].runner == "claude" and steps[0].family == "claude"
    assert all(mc._is_reference(s.key) for s in steps if s.key)


def test_changing_the_file_changes_the_order_without_touching_a_script(tmp_path):
    body = MIN + step("one", model="x1") + "\n" + step("two", model="x2")
    assert [s.model for s in mc.load("review", write(tmp_path, body)).steps] == ["x1", "x2"]
    swapped = MIN + step("two", model="x2") + "\n" + step("one", model="x1")
    assert [s.model for s in mc.load("review", write(tmp_path, swapped)).steps] == ["x2", "x1"]


def test_a_script_run_reads_the_file_named_in_the_environment(tmp_path):
    p = write(tmp_path, MIN + step("only", model="new-model"))
    code = ("import importlib.util,sys;sp=importlib.util.spec_from_file_location('rc',sys.argv[1]);m=importlib.util.module_from_spec(sp);"
            "sp.loader.exec_module(m);print([s[2] for s in m.STEPS])")
    out = subprocess.run([sys.executable, "-c", code, str(HERE / "reviewer-chain.py")], capture_output=True, text=True,
                         env={"MODEL_CHAINS": str(p), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0 and "new-model" in out.stdout, out.stderr


def test_enabled_false_switches_a_step_off(tmp_path):
    body = MIN + step("one", model="x1", chain="draft") + "\n" + step("two", model="x2", extra="enabled = false\n", chain="draft")
    assert [s.model for s in mc.load("draft", write(tmp_path, body)).steps] == ["x1"]


@pytest.mark.parametrize("bad,msg", [
    ("version = 2\n", "version"),
    (MIN + step("a", runner="gpt-cli"), "runner"),
    (MIN + step("a", runner="agent-x"), "runner"),
    (MIN + step("a", family="llama"), "family"),
    (MIN + step("a") + step("a"), "two steps"),
    (MIN, "no [[review]]"),
    ("not toml [[[", "TOML"),
])
def test_a_broken_file_stops_with_a_message(tmp_path, bad, msg):
    with pytest.raises(mc.ConfigError) as e:
        mc.load("review", write(tmp_path, bad))
    assert msg in str(e.value)


def test_a_missing_file_is_a_config_error(tmp_path):
    with pytest.raises(mc.ConfigError):
        mc.load("review", tmp_path / "gone.toml")


def test_the_environment_wins_over_the_shipped_copy(monkeypatch, tmp_path):
    monkeypatch.setenv("MODEL_CHAINS", str(tmp_path / "x.toml"))
    assert mc.config_path() == tmp_path / "x.toml"
    monkeypatch.delenv("MODEL_CHAINS")
    assert mc.config_path() == SHIPPED


def test_without_author_drops_that_family_only():
    c = mc.load("review", TOML)
    kept, dropped = mc.without_author(c.steps, "claude")
    assert {s.family for s in dropped} == {"claude"} and "claude" not in {s.family for s in kept}
    assert mc.without_author(c.steps, None) == (list(c.steps), [])


KEYED = MIN + step("one") + "\n" + step(
    "or1", runner="opencode", model="openrouter/x/first", family="tencent", extra='key = "env:FIRST_KEY"\n') + "\n" + step(
    "or2", runner="opencode", model="openrouter/x/second", family="tencent", extra='key = "env:SECOND_KEY"\n')


def test_a_key_must_be_a_reference_on_an_openrouter_step(tmp_path):
    for runner, model, key in (("opencode", "openrouter/x/y", '"sk-or-plain"'), ("opencode", "openrouter/x/y", "7"),
                               ("opencode", "openrouter/x/y", '""'), ("opencode", "other/z", '"env:KEY"'),
                               ("claude", "claude-haiku-5-5", '"env:KEY"')):
        body = MIN + step("one", runner=runner, model=model, extra=f"key = {key}\n")
        with pytest.raises(mc.ConfigError, match="key") as e:
            mc.load("review", write(tmp_path, body))
        assert "sk-or-plain" not in str(e.value)


def test_key_env_reads_the_steps_own_reference(tmp_path):
    path, asked = write(tmp_path, KEYED), []

    def read(ref):
        asked.append(ref)
        return "secret"
    assert mc.key_env("review", "openrouter/x/second#high", path, read) == {"OPENROUTER_API_KEY": "secret"}
    assert mc.key_env("review", "openrouter/other/model", path, read) == {"OPENROUTER_API_KEY": "secret"}
    assert asked == ["env:SECOND_KEY", "env:FIRST_KEY"]
    assert mc.key_env("review", "claude-haiku-5-5", path, read) == {} == mc.key_env("review", "", path, read)
    assert len(asked) == 2


def test_key_env_fails_without_showing_the_value(tmp_path, monkeypatch):
    path = write(tmp_path, KEYED)
    monkeypatch.delenv("FIRST_KEY", raising=False)
    with pytest.raises(mc.SecretError) as e:
        mc.key_env("review", "openrouter/x/first", path)
    assert "FIRST_KEY" in str(e.value)
    monkeypatch.setenv("FIRST_KEY", "leaky-value")
    assert mc.key_env("review", "openrouter/x/first", path) == {"OPENROUTER_API_KEY": "leaky-value"}


def test_project_config_finds_every_opencode_setting_but_the_scripts_own(tmp_path):
    run = tmp_path / "a" / "run"
    (run / ".opencode" / "agents").mkdir(parents=True)
    own = run / ".opencode" / "agents" / "drafter.md"
    own.write_text("x")
    assert mc.project_config(run, ignore=[own]) is None
    assert mc.project_config(run) == (run / ".opencode").resolve()
    (run / ".opencode" / "opencode.json").write_text("{}")
    assert mc.project_config(run, ignore=[own]) == (run / ".opencode").resolve()
    (run / ".opencode" / "opencode.json").unlink()
    for name in ("opencode.json", "opencode.jsonc"):
        f = tmp_path / "a" / name   # a parent's file counts too
        f.write_text("{}")
        assert mc.project_config(run, ignore=[own]) == f.resolve()
        f.unlink()


def test_a_claude_step_may_carry_an_openrouter_key(tmp_path):
    body = MIN + step("or", runner="claude", model="openrouter/x/y", family="tencent", extra='key = "env:K"\n')
    assert mc.load("review", write(tmp_path, body)).steps[0].key == "env:K"


def test_claude_routed_sends_the_key_to_openrouter_only(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "other-token")
    monkeypatch.setenv("CLAUDE_CODE_USE_BEDROCK", "1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "stale")
    args, env = mc.claude_routed("openrouter/tencent/hy4-flash", {"OPENROUTER_API_KEY": "sk-or-1"})
    assert env["ANTHROPIC_API_KEY"] == "sk-or-1" and env["ANTHROPIC_BASE_URL"] == mc.OPENROUTER_BASE
    assert not {"ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "OPENROUTER_API_KEY"} & set(env)
    assert env["DISABLE_TELEMETRY"] == "1" and env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] == "1"
    assert args[:3] == ["--bare", "--model", "tencent/hy4-flash"]
    assert args[args.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in args and "sk-or-1" not in args
    assert mc.claude_routed("openrouter/a/b#high", {"OPENROUTER_API_KEY": "k"}, cwd="/x")[1]["PWD"] == "/x"
    assert mc.claude_routed("openrouter/a/b#high", {"OPENROUTER_API_KEY": "k"})[0][3:5] == ["--effort", "high"]


def test_only_a_full_openrouter_id_is_routed():
    assert mc.is_openrouter("openrouter/tencent/hy4-flash") and mc.is_openrouter("openrouter/a/b#high")
    for bad in ("openrouter/", "openrouter/x", "openrouter//y", "tencent/hy4-flash", "openrouter/a/b#turbo", "", None):
        assert not mc.is_openrouter(bad) and not mc.is_routed(bad)
        with pytest.raises(mc.ConfigError):
            mc.claude_routed(bad, {"OPENROUTER_API_KEY": "k"})


def test_claude_routed_needs_a_key():
    for key in ({}, {"OPENROUTER_API_KEY": ""}, None):
        with pytest.raises(mc.SecretError, match="needs `key`"):
            mc.claude_routed("openrouter/x/y", key)


def test_a_keyed_claude_step_needs_a_full_openrouter_id(tmp_path):
    body = MIN + step("or", runner="claude", model="openrouter/hy4-flash", family="tencent", extra='key = "env:K"\n')
    with pytest.raises(mc.ConfigError, match="openrouter/<vendor>/<model>"):
        mc.load("review", write(tmp_path, body))


def test_key_env_keeps_a_claude_steps_key_from_opencode_and_matches_an_effort_suffix(tmp_path):
    body = MIN + step("other", model="openrouter/v/other", family="tencent", extra='key = "env:OTHER"\n') + "\n" + step(
        "low", model="openrouter/v/flash#low", family="tencent", extra='key = "env:LOW"\n') + "\n" + step(
        "hi", model="openrouter/v/flash#high", family="tencent", extra='key = "env:HI"\n')
    path, asked = write(tmp_path, body), []

    def read(ref):
        asked.append(ref)
        return "secret"
    assert mc.key_env("review", "openrouter/v/flash#high", path, read, runner="opencode") == {}
    assert mc.key_env("review", "openrouter/v/flash#high", path, read, runner="claude") == {"OPENROUTER_API_KEY": "secret"}
    assert mc.key_env("review", "openrouter/v/flash", path, read, runner="claude") == {"OPENROUTER_API_KEY": "secret"}
    assert asked == ["env:HI", "env:LOW"]   # exact match first, then the base model
    assert mc.key_env("review", "openrouter", path, read, runner="claude") == {} == mc.key_env("review", "openrouter/", path, read)
