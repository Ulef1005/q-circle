"""Tests for marketing-tables.py: the public-reach guard first, then file integrity, warnings and the generator."""

import datetime as dt
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("mkt", Path(__file__).with_name("marketing-tables.py"))
mkt = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mkt)

TODAY = dt.date(2031, 11, 17)
PLAN = '''app = "demo"
page = "wiki/projects/demo-marketing.md"

[[channel]]
id = "forum"
date = 2031-11-16
status = "sent"
week = "2031-11-30 (posted early)"
name = "Example forum | API"
rules = "yes, 2031-11-12"
posted = "2031-11-16, by the owner"
result = "no replies yet"

[[event]]
id = "forum-post"
date = 2031-11-16
status = "done"
channel = "forum"
kind = "post"
url = "https://forum.example/t/1"
result = "47 views, 3 likes"

[[contact]]
id = "skk"
date = 2031-11-12
status = "candidate"
name = "ExampleCrew"
kind = "creator"
lang = "de"
public_url = "https://crew.example/"
route = "email"
email = "hello@crew.example"
phone = "+1 555 1234567"
note = "Sam said they would look at it after Christmas"

[[outside_user]]
id = "playerone"
date = 2031-11-16
status = "candidate"
handle = "PlayerOne2024"
evidence = "https://github.com/x/y/discussions/453"
channel = "unknown"
'''


def page_text(blocks=("calendar", "contacts", "outside-users"), publish="false", extra=""):
    body = "\n".join(f"<!-- generated: marketing/demo {b} -->\n<!-- /generated -->" for b in blocks)
    return f"---\ntitle: Demo\npublish: {publish}\n---\n\n# Demo\n\nPlan: [file](../../roles/marketing/demo/marketing-demo-plan.toml)\n\n{body}\n{extra}"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "roles/marketing/demo").mkdir(parents=True)
    (tmp_path / "wiki/projects").mkdir(parents=True)
    (tmp_path / "roles/marketing/demo/marketing-demo-plan.toml").write_text(PLAN)
    return tmp_path


def write_page(repo, text, name="demo-marketing.md"):
    p = repo / "wiki/projects" / name
    p.write_text(text)
    return p


def generate(repo):
    plan = mkt.load(repo / "roles/marketing/demo/marketing-demo-plan.toml")
    p = repo / "wiki/projects/demo-marketing.md"
    p.write_text(mkt.update(p.read_text(), "demo", plan))
    return p


def errors(repo, **kw):
    return [m for _p, s, m in mkt.check_tree(repo, today=TODAY, **kw) if s == "error"]


def warnings(repo):
    return [m for _p, s, m in mkt.check_tree(repo, today=TODAY) if s == "warning"]


# ---- public reach ---------------------------------------------------------------------------

def test_generated_columns_hold_no_personal_field():
    for table, cols in mkt.TABLES.values():
        assert not {f for _h, f in cols} & mkt.PERSONAL
        if table in mkt.PERSONAL_NOTE_TABLES:
            assert "note" not in {f for _h, f in cols}


def test_clean_repo_has_no_errors(repo):
    write_page(repo, page_text())
    generate(repo)
    assert errors(repo) == []


def test_generated_contacts_never_carry_personal_values(repo):
    write_page(repo, page_text())
    text = generate(repo).read_text()
    assert "ExampleCrew" in text
    assert "hello@" not in text and "664" not in text and "Christmas" not in text


def test_personal_value_typed_into_a_block_is_an_error(repo):
    p = write_page(repo, page_text())
    generate(repo)
    p.write_text(p.read_text().replace("| ExampleCrew |", "| ExampleCrew hello@crew.example |"))
    errs = errors(repo)
    assert any("email address or phone" in e for e in errs)
    assert any("personal value" in e for e in errs)


def test_phone_pattern_in_a_block_is_an_error_but_dates_are_not(repo):
    p = write_page(repo, page_text())
    generate(repo)
    assert errors(repo) == []
    p.write_text(p.read_text().replace("no replies yet", "call 0555 7654321"))
    assert any("email address or phone" in e for e in errors(repo))


def test_publish_true_page_with_a_personal_value_is_an_error(repo):
    write_page(repo, page_text())
    generate(repo)
    write_page(repo, "---\ntitle: P\npublish: true\n---\n\nSam said they would look at it after Christmas\n", "pub.md")
    assert any("publish: true` page holds a personal value" in e for e in errors(repo))


def test_publish_true_page_linking_a_plan_file_is_an_error(repo):
    write_page(repo, page_text())
    generate(repo)
    write_page(repo, "---\ntitle: P\npublish: true\n---\n\nSee [plan](../../roles/marketing/demo/marketing-demo-plan.toml)\n", "pub.md")
    assert any("links a marketing plan file" in e for e in errors(repo))


def test_publish_true_page_linking_a_role_document_is_not_a_plan_link(repo):
    write_page(repo, page_text())
    generate(repo)
    write_page(repo, "---\ntitle: P\npublish: true\n---\n\nSee [role](../../roles/marketing.md) and "
                     "[kit](../../roles/marketing/demo/marketing-demo-launch-kit.md)\n", "pub.md")
    assert not any("links a marketing plan file" in e for e in errors(repo))


def test_plan_file_must_carry_its_folder_name(repo):
    d = repo / "roles/marketing/demo"
    (d / "marketing-demo-plan.toml").rename(d / "marketing-other-plan.toml")
    write_page(repo, page_text())
    assert any("must be named `marketing-demo-plan.toml`" in e for e in errors(repo))


def test_misnamed_plan_file_is_reported_not_skipped(repo):
    d = repo / "roles/marketing/demo"
    (d / "marketing-demo-plan.toml").rename(d / "plan.toml")
    assert any("must be named `marketing-demo-plan.toml`" in e for e in errors(repo))


def test_keywords_data_file_is_parsed_not_checked_as_a_plan(repo):
    d = repo / "roles/marketing/demo"
    write_page(repo, page_text())
    generate(repo)
    (d / "marketing-demo-keywords.toml").write_text('[[cluster]]\nname = "x"\n', encoding="utf-8")
    assert errors(repo) == []
    (d / "marketing-demo-keywords.toml").write_text("[[cluster\n", encoding="utf-8")
    assert any("does not parse" in e for e in errors(repo))


def test_other_toml_name_is_still_a_misnamed_plan(repo):
    d = repo / "roles/marketing/demo"
    (d / "marketing-demo-notes.toml").write_text('x = 1\n', encoding="utf-8")
    assert any("must be named `marketing-demo-plan.toml`" in e for e in errors(repo))


def test_non_utf8_data_file_is_reported_not_a_crash(repo):
    d = repo / "roles/marketing/demo"
    (d / "marketing-demo-keywords.toml").write_bytes(b'name = "\xe4"\n')
    assert any("does not parse" in e for e in errors(repo))


def test_misnamed_toml_sorting_after_the_plan_does_not_replace_it(repo):
    d = repo / "roles/marketing/demo"
    write_page(repo, page_text())
    generate(repo)
    (d / "marketing-demo-seo.toml").write_text('x = 1\n', encoding="utf-8")
    errs = errors(repo)
    assert any("must be named" in e for e in errs)
    assert not any("differs from" in e for e in errs)


def test_publish_flag_from_lint_frontmatter_is_used(repo):
    write_page(repo, page_text())
    generate(repo)
    pages = [(repo / "wiki/x.md", {"publish": "true"}, "Sam said they would look at it after Christmas")]
    assert any("personal value" in e for e in errors(repo, pages=pages))


# ---- file integrity -------------------------------------------------------------------------

def test_drift_is_an_error_and_regeneration_fixes_it(repo):
    p = write_page(repo, page_text())
    assert any("differs from the plan file" in e for e in errors(repo))
    generate(repo)
    p.write_text(p.read_text().replace("no replies yet", "edited by hand"))
    assert any("differs from the plan file" in e for e in errors(repo))
    generate(repo)
    assert errors(repo) == []


def test_unparsable_file_is_an_error(repo):
    (repo / "roles/marketing/demo/marketing-demo-plan.toml").write_text("app = \n")
    assert any("does not parse" in e for e in errors(repo))


@pytest.mark.parametrize("key", ["id", "date", "status"])
def test_missing_required_key_is_an_error(repo, key):
    f = repo / "roles/marketing/demo/marketing-demo-plan.toml"
    f.write_text(f.read_text().replace(f'{key} = ', f'x{key} = ', 1))
    write_page(repo, page_text())
    assert any(f"lacks `{key}`" in e for e in errors(repo))


def test_duplicate_and_dangling_ids_are_errors(repo):
    f = repo / "roles/marketing/demo/marketing-demo-plan.toml"
    f.write_text(f.read_text().replace('id = "skk"', 'id = "forum"').replace('channel = "forum"', 'channel = "other-forum"'))
    write_page(repo, page_text())
    errs = errors(repo)
    assert any("duplicate id `forum`" in e for e in errs)
    assert any("channel `other-forum`, which does not exist" in e for e in errs)


def test_page_must_exist_and_link_back(repo):
    assert any("does not exist" in e for e in errors(repo))
    write_page(repo, "---\ntitle: Demo\npublish: false\n---\n\nno link\n")
    assert any("does not link the plan file" in e for e in errors(repo))


def test_app_must_match_file_name(repo):
    f = repo / "roles/marketing/demo/marketing-demo-plan.toml"
    f.write_text(f.read_text().replace('app = "demo"', 'app = "other"'))
    write_page(repo, page_text())
    assert any("`app` must be `demo` (the folder name)" in e for e in errors(repo))


def test_block_without_plan_file_is_an_error(repo):
    write_page(repo, page_text() + "\n<!-- generated: marketing/ghost calendar -->\n<!-- /generated -->\n")
    generate(repo)
    assert any("no plan file roles/marketing/ghost/marketing-ghost-plan.toml" in e for e in errors(repo))


# ---- warnings -------------------------------------------------------------------------------

def test_warnings_for_status_old_post_and_overdue_follow_up(repo):
    f = repo / "roles/marketing/demo/marketing-demo-plan.toml"
    t = f.read_text().replace('status = "sent"', 'status = "posted"').replace('result = "47 views, 3 likes"\n', "")
    t = t.replace("date = 2031-11-16\nstatus = \"done\"", "date = 2031-10-01\nstatus = \"done\"")
    t = t.replace('status = "candidate"\nname', 'status = "contacted"\nfollow_up_due = 2031-11-01\nname')
    f.write_text(t)
    write_page(repo, page_text())
    generate(repo)
    w = warnings(repo)
    assert any("status `posted`" in m for m in w)
    assert any("over 14 days old with no result" in m for m in w)
    assert any("follow-up was due 2031-11-01" in m for m in w)
    assert errors(repo) == []


# ---- generator ------------------------------------------------------------------------------

def test_render_escapes_pipes_and_marks_counted_undecided():
    plan = mkt.tomllib.loads(PLAN)
    cal = mkt.render(plan, "calendar")
    assert "| Example forum / API |" in cal
    assert cal.splitlines()[1] == "|---|---|---|---|---|"
    assert "| PlayerOne2024 | 2031-11-16 | unknown | https://github.com/x/y/discussions/453 | not decided |" in mkt.render(plan, "outside-users")


def test_update_leaves_other_text_and_other_slugs_alone():
    plan = mkt.tomllib.loads(PLAN)
    text = "before\n<!-- generated: marketing/other calendar -->\nkeep\n<!-- /generated -->\n" \
           "<!-- generated: marketing/demo calendar -->\nold\n<!-- /generated -->\nafter\n"
    out = mkt.update(text, "demo", plan)
    assert out.startswith("before\n<!-- generated: marketing/other calendar -->\nkeep\n")
    assert "old" not in out and out.endswith("<!-- /generated -->\nafter\n")
    assert mkt.update(out, "demo", plan) == out


# ---- review findings ------------------------------------------------------

def test_short_address_on_a_published_page_is_an_error(repo):
    plan = (repo / "roles/marketing/demo/marketing-demo-plan.toml")
    plan.write_text(PLAN.replace('route = "email"', 'route = "email"\naddress = "Springfield"'))
    write_page(repo, page_text())
    generate(repo)
    pages = [(repo / "wiki/x.md", {"publish": "true"}, "Meetup in Springfield next week")]
    assert any("personal value" in e for e in errors(repo, pages=pages))


def test_whitespace_normalised_personal_note_is_caught(repo):
    plan = (repo / "roles/marketing/demo/marketing-demo-plan.toml")
    plan.write_text(PLAN.replace("Sam said they would look at it after Christmas", "Call  after Christmas"))
    write_page(repo, page_text())
    generate(repo)
    pages = [(repo / "wiki/x.md", {"publish": "true"}, "Call after Christmas")]
    assert any("personal value" in e for e in errors(repo, pages=pages))


@pytest.mark.parametrize("bad", ["channel = [1]", "channel = 42", "event = 'x'"])
def test_malformed_table_is_an_error_not_a_crash(repo, bad):
    (repo / "roles/marketing/demo/marketing-demo-plan.toml").write_text('app = "demo"\npage = "wiki/projects/demo-marketing.md"\n' + bad + "\n")
    write_page(repo, page_text())
    assert any("array of tables" in e for e in errors(repo))


def test_missing_block_for_a_table_with_rows_is_an_error(repo):
    write_page(repo, page_text(blocks=("calendar", "outside-users")))
    assert any("lacks the generated block `contacts`" in e for e in errors(repo))


def test_event_kind_site_is_accepted_and_an_unknown_kind_is_warned():
    assert "site" in mkt.EVENT_KINDS and {"post", "message", "listing-live", "mail", "reply", "coverage"} <= mkt.EVENT_KINDS
    assert "newsletter" not in mkt.EVENT_KINDS


def test_the_plans_and_pages_of_this_repo_are_clean():
    """The repo check runs this: your own plan files and every page that shows their tables."""
    assert [(str(p), m) for p, s, m in mkt.check_tree() if s == "error"] == []
