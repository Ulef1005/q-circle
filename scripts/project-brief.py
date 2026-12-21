#!/usr/bin/env python3
"""Orientation brief for one project or app: the project-open skill's first call.

    ./scripts/project-brief.py reading-list     # app page first if one exists, then the project
    ./scripts/project-brief.py my-project       # a project page, completed and abandoned ones too

Prints, in one call, what the orientation brief needs instead of the whole page: where the
page is, its status, the Summary, an outline of `## Plan / Phases` with checkbox counts, the
open questions, every `##` section with its word count (so a section can be read on demand),
the newest entry of the history sibling, and the depth-1 relations in one line each.
A whole page is several thousand tokens; the parts the brief uses are a fraction of that.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import relations  # noqa: E402

ROOT = relations.ROOT
WIKI = relations.WIKI
LINE = 150  # characters kept of a long line


def short(text, width=LINE):
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= width else text[:width - 1] + "…"


def candidates(slug):
    """Pages to open for a slug, in the skill's order: app page, then the project."""
    p = os.path.join(WIKI, "projects")
    a = os.path.join(WIKI, "apps")
    return [
        ("app", os.path.join(a, f"{slug}-app.md")),
        ("app", os.path.join(a, f"{slug}.md")),
        ("project", os.path.join(p, f"{slug}.md")),
        ("project", os.path.join(p, "completed", f"{slug}.md")),
        ("project", os.path.join(p, "abandoned", f"{slug}.md")),
    ]


# Session names that differ from their app or project slug live in handoff.py (SESSION_ALIASES).
from handoff import SESSION_ALIASES, role_sessions  # noqa: E402


def find_pages(slug):
    """The entry page and, for an app, the project page of the same slug (a session name in SESSION_ALIASES
    resolves to its slug). A role session (`<app>-<role>`, handoff.role_sessions) gets its role variation,
    then its app page, then a project page of its name only while that page is active."""
    role = role_sessions(ROOT).get(slug)
    if role:
        _, app, variation = role
        pages = [("role", str(variation)), ("app", os.path.join(WIKI, "apps", f"{app}-app.md"))]
        project = os.path.join(WIKI, "projects", f"{slug}.md")
        if os.path.isfile(project) and parse(open(project, encoding="utf-8").read())[0].get("status") == "active":
            pages.append(("project", project))
        return pages
    slug = SESSION_ALIASES.get(slug, slug)
    found = [(kind, path) for kind, path in candidates(slug) if os.path.isfile(path)]
    pages, seen = [], set()
    for kind, path in found:
        if kind not in seen:
            seen.add(kind)
            pages.append((kind, path))
    return pages


def suggestions(slug):
    out = []
    for dirpath, _, names in os.walk(os.path.join(WIKI, "projects")):
        if "/history" in dirpath:
            continue
        out += [os.path.relpath(os.path.join(dirpath, n), ROOT) for n in names
                if n.endswith(".md") and any(part in n for part in slug.split("-") if len(part) > 3)]
    return sorted(out)[:8]


def parse(text):
    fm, body = {}, text
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            if v and not line.startswith(" "):
                fm[k.strip()] = v.strip().strip('"')
    # Split at `## ` headings outside code fences: a page quoting a template must not end its plan there.
    sections, name, fenced = {}, None, False
    for line in body.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            name = line[3:].strip()
            sections.setdefault(name, "")
        elif name is not None:
            sections[name] += line
    return fm, sections


def phase_outline(text):
    """Status lines and one line per phase, with done/total checkboxes under each phase.

    Phases are the `###` headings when the plan has any (numbered lines under them are steps),
    otherwise top-level numbered items and table rows. An explicit "Current:" line in the plan
    wins over the checkbox marker, which only says where open items start.
    """
    lines, fenced = [], False
    for l in text.splitlines():
        if l.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and l.strip():
            lines.append(l)  # a quoted template or example is not a phase
    head = [short(l.lstrip("> ")) for l in lines[:3]
            if l.startswith((">", "**")) and not re.match(r"\d+\. ", l) and l.lstrip("> ").strip()][:2]
    stated = any(re.search(r"\bcurrent( work| phase)?:", l, re.I) for l in head)
    # `###` headings are the phases when one of them names one; otherwise the phases
    # are numbered items and table rows, and any other `###` heading is shown as a plain separator.
    named = re.compile(r"### +(\S+ +)?(phase|stage)\b|### +\d", re.I)
    by_heading = any(named.match(l) for l in lines)
    phases = []
    for l in lines:
        if by_heading and named.match(l) or not by_heading and re.match(r"(\d+\. |\| *\d|[-*] \*\*(phase|stage) )", l, re.I):
            phases.append([short(l), 0, 0])
        elif not by_heading and l.startswith("### "):
            phases.append([short(l), 0, 0])
        elif phases and re.match(r"\s*- \[[ xX]\]", l):
            phases[-1][2] += 1
            phases[-1][1] += l.strip().startswith(("- [x]", "- [X]"))
    marked = [p for p in phases if re.search(r"[(*]\s*current\s*[)*]", p[0], re.I)]
    stated = stated or bool(marked)
    out, open_marked = head, False
    for name, done, total in phases[:20]:
        mark = "  <- stated current" if marked and name == marked[0][0] else ""
        if total:
            mark = f"  [{done}/{total}]" + mark
            if done < total and not open_marked and not stated:
                mark += "  <- first with open items"
                open_marked = True
        out.append(f"  {name}{mark}")
    if len(phases) > 20:
        out.append(f"  … {len(phases) - 20} more")
    return out


def history_latest(path):
    sib = os.path.join(os.path.dirname(path), "history",
                       os.path.basename(path)[:-3] + "-history.md")
    if not os.path.isfile(sib):
        return None, None
    with open(sib, encoding="utf-8") as fh:
        found = re.findall(r"(?m)^((?:### \[|- )(\d{4}-\d{2}-\d{2})\b.*)$", fh.read())
    lines, entries = [f[0] for f in found], [f[1] for f in found]
    if not lines:
        return os.path.relpath(sib, ROOT), None
    # Newest date wins; on a tie, the entry nearest the newer end, whichever way the file runs.
    newest = max(entries)
    ties = [l for d, l in zip(entries, lines) if d == newest]
    ascending = entries[0] < entries[-1]
    pick = short(ties[-1] if ascending else ties[0], 120)
    return os.path.relpath(sib, ROOT), pick + (f" (+{len(ties) - 1} more that day)" if len(ties) > 1 else "")


def relation_lines(slug, edges):
    hops = relations.neighbourhood(edges, slug, 1).get(1, [])
    out = []
    for direction, e in hops:
        if direction == "out":
            out.append(f"  -> {e['predicate']} {short(e['note'], 70)}")
        else:
            out.append(f"  <- {e['subject']} {e['predicate']}")
    return out


def role_line(variation):
    """The role page's "Start Prompt role line" block for a variation, placeholders filled; [] when absent.

    `roles/<role>/<app>/<role>-<app>.md` -> `roles/<role>.md`, the first fenced block after the marker.
    `<session-name>` becomes `<app>-<role>`, `<app>` in a path the slug, elsewhere the app page's title
    without "(app)"."""
    app = os.path.basename(os.path.dirname(variation))
    role = os.path.basename(os.path.dirname(os.path.dirname(variation)))
    page = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(variation))), f"{role}.md")
    try:
        text = open(page, encoding="utf-8").read()
    except OSError:
        return []
    m = re.search(r"Start Prompt role line.*?\n```[^\n]*\n(.*?)\n```", text, re.S)
    if not m:
        return []
    title = app
    app_page = os.path.join(WIKI, "apps", f"{app}-app.md")
    if os.path.isfile(app_page):
        title = re.sub(r"\s*\(app\)\s*$", "", parse(open(app_page, encoding="utf-8").read())[0].get("title", app)) or app
    body = m.group(1).replace("<session-name>", f"{app}-{role}")
    body = re.sub(r"(?<=[-/])<app>|<app>(?=[./-])", app, body).replace("<app>", title)  # paths take the slug
    return [l for l in body.splitlines() if l.strip()]


def brief(kind, path, edges):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    fm, sections = parse(text)
    slug = os.path.basename(path)[:-3]
    rel = os.path.relpath(path, ROOT)
    out = [f"# {fm.get('title', slug)} — {fm.get('status') or kind}",
           f"{kind}: {rel} ({len(text.split())} words)"]
    if "Summary" in sections:
        summary = "\n".join(l.lstrip("> ") for l in sections["Summary"].splitlines())
        out += ["", "Summary:", short(summary, 900)]
    if kind == "role" and "Role Sentence" in sections:
        # In full: it replaces the Start Prompt's role sentence for this session.
        out += ["", "Role Sentence:"] + [f"  {l.strip()}" for l in sections["Role Sentence"].splitlines() if l.strip()]
    elif kind == "role":
        out += ["", "Role Sentence (none in the variation; the role page's Start Prompt role line):"]
        out += [f"  {l}" for l in role_line(path)] or ["  not found on the role page"]
    if "Plan / Phases" in sections:
        out += ["", "Plan / Phases:"] + phase_outline(sections["Plan / Phases"])
    if "Open Questions" in sections:
        # Every top-level bullet but a ticked one: some pages write open questions as plain bullets.
        qs = [short(l.strip()) for l in sections["Open Questions"].splitlines()
              if re.match(r"[-*] ", l) and not re.match(r"[-*] \[[xX]\]", l)]
        out += ["", f"Open questions ({len(qs)}):"] + [f"  {q}" for q in qs[:15]]
        if len(qs) > 15:
            out.append(f"  … {len(qs) - 15} more")
    out += ["", "Sections (words): " + ", ".join(f"{name} ({len(body.split())})"
                                                for name, body in sections.items())]
    sib, latest = history_latest(path)
    out.append(f"History: {sib} — newest: {latest}" if sib else "History: none")
    rels = relation_lines(slug, edges)
    out += ["", f"Relations ({len(rels)}, depth 1):" if rels else "Relations: none yet (normal)"] + rels
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="project or app slug, e.g. reading-list")
    args = ap.parse_args()
    slug = os.path.basename(args.slug)[:-3] if args.slug.endswith(".md") else args.slug
    pages = find_pages(slug)
    if not pages:
        print(f"{slug}: no project or app page found.")
        hints = suggestions(slug)
        if hints:
            print("Similar: " + ", ".join(hints))
        print("To create one, use project-start.")
        return 2
    edges = relations.load_edges()
    blocks = [brief(kind, path, edges) for kind, path in pages]
    print("\n\n".join("\n".join(b) for b in blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
