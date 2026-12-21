"""project-brief.py: page resolution order and the brief's parts, on a temporary wiki."""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("project_brief", HERE / "project-brief.py")
brief = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brief)

PROJECT = """---
title: "Demo"
type: project
status: active
---

# Demo

## Summary

> **Note.** Builds a demo.

## Relations

| Subject | Predicate | Object |
|---|---|---|
| [demo](demo.md) | runs_on | [server](../other/server.md) |

## Plan / Phases

**Plan approved 2031-10-21.**

1. **One** first phase
   - [x] 1.1 done
2. **Two** second phase
   - [x] 2.1 done
   - [ ] 2.2 open

3. **Three** unindented checkboxes
- [ ] 3.1 unindented open

```markdown
## Not a section
### Not a phase
- [ ] not a step
```

## Open Questions

- [ ] Which colour?
- A plain-bullet question?
- [x] Settled one

## Log

[Full log](history/demo-history.md).
"""


@pytest.fixture
def wiki(tmp_path, monkeypatch):
    root = tmp_path
    w = root / "wiki"
    for d in ("apps", "projects/completed", "projects/abandoned", "projects/history", "other"):
        (w / d).mkdir(parents=True)
    (w / "projects/demo.md").write_text(PROJECT)
    (w / "projects/history/demo-history.md").write_text(
        "---\ntype: project-history\n---\n\n## Change History\n\n### [2031-10-21] Newest\n\n### [2031-10-01] Older\n")
    (w / "other/demo-deployment.md").write_text(
        "## Relations\n\n| Subject | Predicate | Object |\n|---|---|---|\n"
        "| [demo-deployment](demo-deployment.md) | part_of | [demo](../../projects/demo.md) |\n")
    for mod in (brief, brief.relations):
        monkeypatch.setattr(mod, "ROOT", str(root))
        monkeypatch.setattr(mod, "WIKI", str(w))
    return w


def run(slug):
    pages = brief.find_pages(slug)
    edges = brief.relations.load_edges()
    return pages, "\n".join("\n".join(brief.brief(k, p, edges)) for k, p in pages)


def test_project_brief_parts(wiki):
    pages, text = run("demo")
    assert [k for k, _ in pages] == ["project"]
    assert "# Demo — active" in text
    assert "**Note.** Builds a demo." in text and "> **Note" not in text
    assert "1. **One** first phase  [1/1]" in text
    assert "2. **Two** second phase  [1/2]  <- first with open items" in text
    assert "3. **Three** unindented checkboxes  [0/1]" in text  # unindented checkboxes count
    assert "Not a section (" not in text and "Not a phase" not in text  # a fenced heading does not split the page
    assert "Open questions (2):" in text and "Which colour?" in text and "plain-bullet question" in text and "Settled one" not in text
    assert "newest: ### [2031-10-21] Newest" in text
    assert "-> runs_on server" in text and "<- demo-deployment part_of" in text


def test_app_page_comes_first_then_project(wiki):
    (wiki / "apps/demo-app.md").write_text("---\ntitle: Demo App\n---\n\n## Summary\n\nThe app.\n")
    pages, text = run("demo")
    assert [k for k, _ in pages] == ["app", "project"]
    assert text.index("Demo App") < text.index("# Demo — active")


def test_completed_and_missing(wiki):
    (wiki / "projects/completed/old.md").write_text("---\ntitle: Old\nstatus: completed\n---\n")
    assert run("old")[0][0][1].endswith("projects/completed/old.md")
    (wiki / "projects/abandoned/dropped.md").write_text("---\ntitle: Dropped\nstatus: abandoned\n---\n")
    assert run("dropped")[0][0][1].endswith("projects/abandoned/dropped.md")
    assert brief.find_pages("missing") == []


def test_stated_current_phase_wins_and_steps_are_not_phases():
    plan = """**Approved.** Current work: Phase 2.

### Phase 1 — Pilot
1. step one
2. step two
- [ ] 1.1 left open on purpose

### Phase 2 — Build
- [ ] 2.1 open
"""
    out = "\n".join(brief.phase_outline(plan))
    assert "Current work: Phase 2." in out
    assert "first with open items" not in out
    assert "step one" not in out and "### Phase 2 — Build  [0/1]" in out


def test_numbered_phases_survive_an_unrelated_heading():
    plan = """**Approved.**

### Status 2031-10-20
| Phase | State |
| 1 Prerequisites | Paused |

1. **Prerequisites** — key
2. **Bake-off** — test

### Candidate: a side idea
"""
    out = "\n".join(brief.phase_outline(plan))
    assert "1. **Prerequisites** — key" in out and "2. **Bake-off** — test" in out
    assert "### Status 2031-10-20" in out and "| 1 Prerequisites | Paused |" in out


def test_heading_marked_current_wins():
    plan = """### Phase 0 — Gate *(current)*
### Phase 1 — Build
- [ ] 1.1 open
"""
    out = "\n".join(brief.phase_outline(plan))
    assert "*(current)*  <- stated current" in out and "first with open items" not in out


def test_newest_history_entry_in_an_oldest_first_file(wiki):
    (wiki / "projects/history/demo-history.md").write_text(
        "## Change History\n\n### [2031-10-01] Created\n\n### [2031-10-05] Reviewed\n\n### [2031-10-05] Amended\n")
    _, text = run("demo")
    assert "newest: ### [2031-10-05] Amended (+1 more that day)" in text


def test_bullet_phases():
    out = "\n".join(brief.phase_outline("- **Phase 0 — Done**\n- **Phase 1 — Next** (open)\n"))
    assert "- **Phase 0 — Done**" in out and "- **Phase 1 — Next** (open)" in out


def test_one_phase_heading_keeps_numbered_steps_subordinate_and_current_is_a_marker():
    out = "\n".join(brief.phase_outline("### Phase 1 — Reference *(do first)*\n1. step\n- [ ] open\n"
                                         "### Phase 2 — Reconcile current state *(completed)*\n"))
    assert "1. step" not in out and "Phase 1 — Reference *(do first)*  [0/1]" in out
    assert "stated current" not in out


def _role_wiki(wiki, project_status=None):
    roles = wiki.parent / "roles"
    (roles / "marketing/demo").mkdir(parents=True)
    (roles / "marketing.md").write_text("---\ntitle: Marketing\n---\n")
    (roles / "marketing/demo/marketing-demo.md").write_text(
        "---\ntitle: Marketing Role — Demo\n---\n\n## Summary\n\nVariation.\n\n## Role Sentence\n\n> You sell the demo.\n")
    (wiki / "apps/demo-app.md").write_text("---\ntitle: Demo App\nstatus: live\n---\n\n## Summary\n\nThe app.\n")
    if project_status:
        (wiki / "projects/demo-marketing.md").write_text(f"---\ntitle: Demo Marketing\nstatus: {project_status}\n---\n")


def test_role_session_gets_variation_then_app(wiki):
    _role_wiki(wiki)
    pages, text = run("demo-marketing")
    assert [k for k, _ in pages] == ["role", "app"]
    assert "Role Sentence:" in text and "> You sell the demo." in text
    assert text.index("Marketing Role — Demo") < text.index("Demo App")
    (wiki.parent / "roles/marketing/demo/marketing-demo.md").write_text("---\ntitle: V\n---\n\n## Summary\n\nV.\n")
    text = run("demo-marketing")[1]
    assert "none in the variation; the role page's Start Prompt role line" in text and "not found on the role page" in text
    (wiki.parent / "roles/marketing.md").write_text(
        "---\ntitle: Marketing\n---\n\n**Start Prompt role line.** It replaces x.\n\n```\nYou sell <app> as <session-name>; see roles/marketing-<app>.md and <app>/.\n```\n")
    assert "  You sell Demo App as demo-marketing; see roles/marketing-demo.md and demo/." in run("demo-marketing")[1]


def test_role_session_keeps_its_project_page_only_while_active(wiki):
    _role_wiki(wiki, "active")
    assert [k for k, _ in run("demo-marketing")[0]] == ["role", "app", "project"]
    (wiki / "projects/demo-marketing.md").unlink()
    (wiki / "projects/completed/demo-marketing.md").write_text("---\ntitle: X\nstatus: completed\n---\n")
    assert [k for k, _ in run("demo-marketing")[0]] == ["role", "app"]
