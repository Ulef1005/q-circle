"""Tests for scripts/reviewer-chain.py: the fixed order of reviewers and when the chain moves on."""
import importlib.util
from pathlib import Path
import os
os.environ["MODEL_CHAINS"] = str(Path(__file__).with_name("fixtures") / "model-chains-test.toml")   # the tests pin their own chain, not the shipped file

SPEC = importlib.util.spec_from_file_location("reviewer_chain", Path(__file__).with_name("reviewer-chain.py"))
rc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rc)

MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "openrouter/tencent/hy4", "openrouter/amazon/nova"]


def chain(results, extra_args=()):
    """Run main() with a runner that answers `results` in order and records the model it was asked."""
    calls = []
    answers = iter(results)

    def runner(script, extra, repo, target, out, limit):
        calls.append((script, extra[1]))
        return next(answers)
    code = rc.main(["repo", "HEAD", "--out", "/tmp/x", *extra_args], runner=runner)
    return code, calls


def test_first_reviewer_answers(capsys):
    code, calls = chain([(0, "/tmp/x/report.md", "")])
    assert code == 0 and calls == [("claude-review.py", MODELS[0])]
    assert capsys.readouterr().out.splitlines() == ["reviewer: Claude Haiku", "/tmp/x/report.md"]


def test_the_order_is_the_files_order_and_each_runner_has_its_script():
    code, calls = chain([(75, "", "limit")] * 3 + [(0, "r.md", "")])
    assert code == 0 and [m for _, m in calls] == MODELS
    assert [s for s, _ in calls] == ["claude-review.py", "claude-review.py", "opencode-review.py", "opencode-review.py"]


def test_a_steps_flags_reach_its_extra_arguments():
    assert rc.STEPS[0][2] == ["--model", "claude-haiku-5-5", "--effort", "max"]
    assert rc.STEPS[2][2] == ["--model", "openrouter/tencent/hy4"]


def test_every_reviewer_failing_exits_76_for_asking_the_owner(capsys):
    code, calls = chain([(75, "", "limit")] * 4)
    assert code == 76 and [m for _, m in calls] == MODELS
    assert "every reviewer failed" in capsys.readouterr().err


def test_usage_error_at_the_first_step_stops_the_chain():
    code, calls = chain([(2, "", "nothing to review")])
    assert code == 2 and len(calls) == 1


def test_export_failure_at_a_later_step_still_falls_through():
    code, calls = chain([(75, "", "limit"), (2, "", "export failed"), (0, "r.md", "")])
    assert code == 0 and [m for _, m in calls] == MODELS[:3]


def test_empty_stdout_with_exit_zero_counts_as_no_report():
    code, calls = chain([(0, "", ""), (0, "r.md", "")])
    assert code == 0 and [m for _, m in calls] == MODELS[:2]


def test_author_claude_leaves_the_other_families():
    code, calls = chain([(0, "r.md", "")], extra_args=["--author", "claude"])
    assert code == 0 and [m for _, m in calls] == [MODELS[2]]


def test_author_tencent_skips_that_step_only():
    code, calls = chain([(75, "", "limit")] * 2 + [(0, "r.md", "")], extra_args=["--author", "tencent"])
    assert code == 0 and [m for _, m in calls] == [MODELS[0], MODELS[1], MODELS[3]]


def test_author_amazon_leaves_the_rest_in_order():
    code, calls = chain([(75, "", "limit")] * 3, extra_args=["--author", "amazon"])
    assert code == 76 and [m for _, m in calls] == MODELS[:3]


def test_author_without_a_step_changes_nothing():
    code, calls = chain([(0, "r.md", "")], extra_args=["--author", "gpt"])
    assert code == 0 and [m for _, m in calls] == [MODELS[0]]
