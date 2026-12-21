"""The wiki contract (CLAUDE.md) names only files that exist, and the page templates fit the scripts that read them."""
import datetime
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import handoff  # noqa: E402
import relations  # noqa: E402

TEXT = (ROOT / "CLAUDE.md").read_text()
TEMPLATES = sorted((ROOT / "wiki/templates").glob("*.md"))
MADE_BY_THE_USER = {"q-circle.toml", "scripts/session-roster.toml", "scripts/repo-registry.toml",   # copied from their .example files
                    "wiki/projects/completed/", "wiki/projects/abandoned/"}     # made with the first such project


def named_paths():
    words = re.findall(r"(?<![\w./-])((?:wiki|roles|standard|skills|scripts|template)/[\w./-]*|q-circle\.toml)", TEXT)
    return sorted({w.rstrip(".") for w in words})


def test_every_file_the_contract_names_exists():
    missing = []
    for p in named_paths():
        if p in MADE_BY_THE_USER:
            assert p.endswith("/") or (ROOT / (p + ".example")).is_file(), p
        elif not (ROOT / p).exists():
            missing.append(p)
    assert "scripts/handoff.py" in named_paths() and not missing


def test_the_contract_stays_short():
    assert len(TEXT.split()) < 1800


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: p.stem)
def test_a_template_has_settings_a_heading_and_a_summary(path):
    fm, body = handoff.parse_fm(path.read_text())
    assert fm and fm["title"] and fm["type"]
    assert body.strip().startswith("# " + fm["title"]) and "\n## Summary\n" in body


def test_a_handoff_made_from_the_template_passes_the_check():
    text = (ROOT / "wiki/templates/handoff.md").read_text().replace("<session-name>", "reading-list")
    text = text.replace("YYYY-MM-DD", "2023-11-12")
    text = handoff.set_fields(text, {"written": "2023-11-12T10:15:34Z", "base": "a3cc527c"})
    fm, body = handoff.parse_fm(text)
    found = handoff.check(Path("reading-list-handoff.md"), fm, body, {"reading-list"}, datetime.date(2023, 11, 13))
    assert found == []


def test_the_templates_add_nothing_to_the_relations():
    assert not [e for e in relations.load_edges() if Path(e["stored_in"]).parts[:2] == ("wiki", "templates")]


def test_the_index_has_a_section_for_every_kind_of_page():
    index = (ROOT / "wiki/index.md").read_text()
    assert {"Ideas", "Projects", "Apps", "Roles", "Knowledge"} <= set(re.findall(r"^## (.+)$", index, re.M))
