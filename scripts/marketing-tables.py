#!/usr/bin/env python3
"""Marketing plan files: generate the project-page tables and check the files .

    ./scripts/marketing-tables.py reading-list            # write the generated blocks on the plan's page
    ./scripts/marketing-tables.py reading-list --check    # exit 1 when the page differs from the file
    ./scripts/marketing-tables.py --check                 # every plan file
    ./scripts/marketing-tables.py reading-list --dry-run  # print the blocks, write nothing

A plan file is `roles/marketing/<slug>/marketing-<slug>-plan.toml` (the slug is the folder). Data flows from the file to the page, never back:
the page carries `<!-- generated: marketing/<slug> <table> -->` ... `<!-- /generated -->` and only the
text between the markers is replaced. Only non-personal columns are ever written: the plan file holds
contact details, the page never does. A folder may also hold `marketing-<slug>-keywords.toml` (`DATA_KINDS`): it is parsed, not checked as a plan. `check_tree()` returns the findings for a repo check to report.
"""

import argparse
import datetime as dt
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN_DIR = Path("roles/marketing")
PLAN_GLOB = "*/*.toml"   # every .toml in an app folder, so a misnamed plan file is reported, not skipped
DATA_KINDS = ("keywords",)   # other data files an app folder may hold, `marketing-<slug>-<kind>.toml`: parsed, not checked as a plan
PLAN_NAME_RE = re.compile(r"marketing-[a-z0-9-]+-plan\.toml")   # what a `publish: true` page may not link


def slug_of(path):
    """The app slug of a plan file: its folder name."""
    return Path(path).parent.name


def is_data_file(path):
    return path.name in {f"marketing-{slug_of(path)}-{k}.toml" for k in DATA_KINDS}


def plan_candidates(root):
    """Every .toml in an app folder that is not a named data file: a misnamed plan file is reported, not skipped."""
    return [p for p in sorted((Path(root) / PLAN_DIR).glob(PLAN_GLOB)) if not is_data_file(p)]


def plan_file(root, slug):
    return Path(root) / PLAN_DIR / slug / f"marketing-{slug}-plan.toml"


def plan_rel(slug):
    return f"{PLAN_DIR}/{slug}/marketing-{slug}-plan.toml"

# Fields that may hold personal data: they stay in the plan file. No page gets them, and no script sends them to a
# model; the marketing advisor may read the file itself (standard/marketing.md).
PERSONAL = {"email", "phone", "address"}
PERSONAL_NOTE_TABLES = {"contact", "outside_user"}   # in these tables `note` is personal too

REQUIRED = ("id", "date", "status")
FIELDS = {
    "channel": {"id", "date", "status", "week", "name", "rules", "posted", "result", "url", "note"},
    "event": {"id", "date", "status", "channel", "kind", "url", "result", "note"},
    "contact": {"id", "date", "status", "name", "kind", "lang", "public_url", "route", "contacted",
                "follow_up_due", "outcome", "url", "note"} | PERSONAL,
    "outside_user": {"id", "date", "status", "handle", "evidence", "channel", "counted", "url", "note"} | PERSONAL,
}
STATUS = {
    "channel": {"planned", "sent", "live", "done", "dropped"},
    "event": {"done", "planned", "dropped"},
    "contact": {"candidate", "contacted", "answered", "closed", "dropped"},
    "outside_user": {"candidate", "confirmed", "dropped"},
}
EVENT_KINDS = {"post", "message", "listing-live", "mail", "reply", "coverage", "site"}   # "site": a website relaunch or major change of the public site
ROUTES = {"email", "form", "forum", "discord", "none"}

# Generated tables: block name -> (plan table, [(header, field)]). Never a personal field.
TABLES = {
    "calendar": ("channel", [("Week", "week"), ("Channel", "name"), ("Rules checked", "rules"),
                             ("Posted", "posted"), ("Result", "result")]),
    "contacts": ("contact", [("Name", "name"), ("Kind", "kind"), ("Lang", "lang"), ("Route", "route"),
                             ("Contacted", "contacted"), ("Follow-up", "follow_up_due"), ("Outcome", "outcome")]),
    "outside-users": ("outside_user", [("Handle", "handle"), ("Since", "date"), ("Channel", "channel"),
                                       ("Evidence", "evidence"), ("Counted", "counted")]),
}

BLOCK_RE = re.compile(r"<!-- generated: marketing/([a-z0-9-]+) ([a-z-]+) -->\n(.*?)<!-- /generated -->", re.S)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# International (+1 555 ...) or a national number with a leading 0 (0555 1234567); dates and counts do not match.
PHONE_RE = re.compile(r"(?<![\w+])\+\d{1,3}[ ()/-]*\d[\d ()/-]{5,}\d|\b0\d{2,4}[ /-]\d{4,}\b")
# Shorter values would match everywhere. Contact fields (email, phone, address) are checked from 3 characters:
# a town as the address is a leak. The free-text `note` keeps the higher floor.
MIN_PERSONAL_LEN = 3
MIN_NOTE_LEN = 6
# Which generated block each plan table must have on the page once it holds rows.
REQUIRED_BLOCKS = {"channel": "calendar", "contact": "contacts", "outside_user": "outside-users"}


def load(path):
    with open(path, "rb") as f:
        return tomllib.load(f)


def cell(value):
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return " ".join(str(value).replace("|", "/").split())


def render(plan, block):
    table, cols = TABLES[block]
    lines = ["| " + " | ".join(h for h, _ in cols) + " |", "|" + "---|" * len(cols)]
    for row in plan.get(table, []):
        vals = []
        for _h, f in cols:
            v = row.get(f)
            if f == "counted" and v is None:
                v = "not decided"
            vals.append(cell(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines) + "\n"


def update(text, slug, plan):
    """Replace every generated block of this slug; other text is left as it is."""
    def sub(m):
        if m.group(1) != slug or m.group(2) not in TABLES:
            return m.group(0)
        return f"<!-- generated: marketing/{slug} {m.group(2)} -->\n{render(plan, m.group(2))}<!-- /generated -->"
    return BLOCK_RE.sub(sub, text)


def page_path(root, plan):
    page = plan.get("page")
    return (root / page) if isinstance(page, str) and page else None


def personal_values(plan):
    out = set()
    for table, rows in plan.items():
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            keys = {k: MIN_PERSONAL_LEN for k in PERSONAL}
            if table in PERSONAL_NOTE_TABLES:
                keys["note"] = MIN_NOTE_LEN
            for k, floor in keys.items():
                v = row.get(k)
                if isinstance(v, str) and len(v.strip()) >= floor:
                    # also the form `cell()` would render, so whitespace or a pipe cannot hide it from the check
                    out.update({v.strip(), cell(v)})
    return out


def check_plan(root, path, today):
    """Findings for one plan file: (path, 'error'|'warning', message)."""
    f = []
    try:
        plan = load(path)
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        return [(path, "error", f"does not parse: {e}")], None
    slug = slug_of(path)
    if path.name != f"marketing-{slug}-plan.toml":
        f.append((path, "error", f"the plan file must be named `marketing-{slug}-plan.toml` (its folder is `{slug}`)"))
    if plan.get("app") != slug:
        f.append((path, "error", f"`app` must be `{slug}` (the folder name)"))
    ids = {}
    for table in FIELDS:
        rows = plan.get(table, [])
        if not isinstance(rows, list):
            f.append((path, "error", f"`{table}` must be an array of tables ([[{table}]])"))
            plan[table] = []   # later checks skip it
            continue
        if not all(isinstance(r, dict) for r in rows):
            f.append((path, "error", f"`{table}` must be an array of tables ([[{table}]])"))
            plan[table] = []   # later checks skip it
            continue
        for i, row in enumerate(rows):
            where = f"[[{table}]] #{i + 1}"
            for k in REQUIRED:
                if k not in row:
                    f.append((path, "error", f"{where} lacks `{k}`"))
            if "date" in row and not isinstance(row["date"], dt.date):
                f.append((path, "error", f"{where} `date` is not a TOML date"))
            rid = row.get("id")
            if rid is not None:
                if rid in ids:
                    f.append((path, "error", f"duplicate id `{rid}` ({ids[rid]} and {table})"))
                ids[rid] = table
            for k in sorted(set(row) - FIELDS[table]):
                f.append((path, "warning", f"{where} has unknown key `{k}`"))
            st = row.get("status")
            if st is not None and st not in STATUS[table]:
                f.append((path, "warning", f"{where} status `{st}` not one of {sorted(STATUS[table])}"))
    for k in sorted(set(plan) - set(FIELDS) - {"app", "page"}):
        f.append((path, "warning", f"unknown top-level key `{k}`"))
    channels = {r.get("id") for r in plan.get("channel", []) if isinstance(r, dict)}
    for table in ("event", "outside_user"):
        for row in plan.get(table, []):
            ch = row.get("channel")
            if ch and ch != "unknown" and ch not in channels:
                f.append((path, "error", f"[[{table}]] `{row.get('id')}` names channel `{ch}`, which does not exist"))
    for row in plan.get("event", []):
        if row.get("kind") not in EVENT_KINDS:
            f.append((path, "warning", f"[[event]] `{row.get('id')}` kind `{row.get('kind')}` not one of {sorted(EVENT_KINDS)}"))
        d = row.get("date")
        if (row.get("kind") in {"post", "message"} and row.get("status") == "done" and isinstance(d, dt.date)
                and (today - d).days > 14 and not row.get("result")):
            f.append((path, "warning", f"[[event]] `{row.get('id')}` is over 14 days old with no result recorded"))
    for row in plan.get("contact", []):
        if row.get("route") is not None and row.get("route") not in ROUTES:
            f.append((path, "warning", f"[[contact]] `{row.get('id')}` route `{row.get('route')}` not one of {sorted(ROUTES)}"))
        due = row.get("follow_up_due")
        if isinstance(due, dt.date) and due < today and row.get("status") == "contacted":
            f.append((path, "warning", f"[[contact]] `{row.get('id')}` follow-up was due {due}"))
    page = page_path(root, plan)
    if page is None:
        f.append((path, "error", "`page` (the marketing project page, repo-relative) is missing"))
    elif not page.is_file():
        f.append((path, "error", f"`page` {plan['page']} does not exist"))
    elif plan_rel(slug) not in page.read_text(encoding="utf-8"):
        f.append((path, "error", f"{plan['page']} does not link the plan file"))
    else:
        have = {m.group(2) for m in BLOCK_RE.finditer(page.read_text(encoding="utf-8")) if m.group(1) == slug}
        for table, block in REQUIRED_BLOCKS.items():
            if plan.get(table) and block not in have:
                f.append((path, "error", f"{plan['page']} lacks the generated block `{block}` for [[{table}]]"))
    return f, plan


def check_tree(root=ROOT, pages=None, today=None):
    """The repo check. `pages`: iterable of (path, frontmatter dict, full text); read from disk when None."""
    root = Path(root)
    today = today or dt.date.today()
    findings = []
    for table, cols in TABLES.values():
        bad = {fld for _h, fld in cols} & PERSONAL
        if bad:
            findings.append((root / "scripts/marketing-tables.py", "error", f"personal field(s) {sorted(bad)} as generated columns"))
    plans = {}
    for path in sorted((root / PLAN_DIR).glob(PLAN_GLOB)):
        if is_data_file(path):
            try:
                load(path)
            except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
                findings.append((path, "error", f"does not parse: {e}"))
            continue
        f, plan = check_plan(root, path, today)
        findings += f
        if plan is not None and path.name == f"marketing-{slug_of(path)}-plan.toml":   # a misnamed file never replaces the real plan
            plans[slug_of(path)] = plan
    if pages is None:
        pages = []
        for p in sorted([*(root / "wiki").rglob("*.md"), *(root / "roles").rglob("*.md")]):
            text = p.read_text(encoding="utf-8", errors="replace")
            m = re.match(r"---\n(.*?)\n---\n", text, re.S)
            fm = {"publish": "true"} if m and re.search(r"^publish:\s*true\s*$", m.group(1), re.M) else {}
            pages.append((p, fm, text))
    secret = {slug: personal_values(plan) for slug, plan in plans.items()}
    all_secret = set().union(*secret.values()) if secret else set()
    for p, fm, text in pages:
        published = str(fm.get("publish", "")).lower() == "true"
        blocks = list(BLOCK_RE.finditer(text))
        if published and PLAN_NAME_RE.search(text):
            findings.append((p, "error", "a `publish: true` page links a marketing plan file"))
        if published:
            for v in all_secret:
                if v in text:
                    findings.append((p, "error", "a `publish: true` page holds a personal value from a marketing plan file"))
                    break
        for m in blocks:
            slug, block, content = m.group(1), m.group(2), m.group(3)
            label = f"generated block marketing/{slug} {block}"
            if block not in TABLES:
                findings.append((p, "error", f"{label}: unknown table (one of {sorted(TABLES)})"))
                continue
            if EMAIL_RE.search(content) or PHONE_RE.search(content):
                findings.append((p, "error", f"{label} holds an email address or phone number"))
            if any(v in content for v in all_secret):
                findings.append((p, "error", f"{label} holds a personal value from a plan file"))
            if slug not in plans:
                findings.append((p, "error", f"{label}: no plan file {plan_rel(slug)}"))
            elif content != render(plans[slug], block):
                findings.append((p, "error", f"{label} differs from the plan file; run scripts/marketing-tables.py {slug}"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slug", nargs="?", help="app slug (file roles/marketing/<slug>/marketing-<slug>-plan.toml); all when omitted")
    ap.add_argument("--check", action="store_true", help="exit 1 when a page differs from its plan file")
    ap.add_argument("--dry-run", action="store_true", help="print the generated blocks, write nothing")
    a = ap.parse_args(argv)
    files = [plan_file(ROOT, a.slug)] if a.slug else plan_candidates(ROOT)
    if not files:
        print("marketing-tables: no plan files")
        return 0
    status = 0
    for path in files:
        findings, plan = check_plan(ROOT, path, dt.date.today())
        errors = [m for _p, s, m in findings if s == "error"]
        if plan is None or errors:
            for m in errors:
                print(f"{path.relative_to(ROOT)}: {m}", file=sys.stderr)
            status = 1
            continue
        page = page_path(ROOT, plan)
        old = page.read_text(encoding="utf-8")
        new = update(old, slug_of(path), plan)
        if a.dry_run:
            for block in TABLES:
                print(f"--- {block}\n{render(plan, block)}")
        elif a.check:
            if new != old:
                print(f"{plan['page']}: generated blocks differ from {path.relative_to(ROOT)}", file=sys.stderr)
                status = 1
        elif new != old:
            page.write_text(new, encoding="utf-8")
            print(f"{plan['page']}: generated blocks written")
        else:
            print(f"{plan['page']}: up to date")
    return status


if __name__ == "__main__":
    sys.exit(main())
