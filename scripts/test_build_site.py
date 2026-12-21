"""The published website: built from the real site, every local link and file it uses is there and nothing points out of it."""
import html
import importlib.util
import pathlib
import re

import pytest

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("build_site", HERE / "build-site.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    return bs.build(tmp_path_factory.mktemp("site"))


def test_every_local_link_and_file_is_there(out):
    missing = []
    for page in out.glob("*.html"):
        for ref in re.findall(r'\b(?:href|src)="([^"]*)"', page.read_text()):
            ref = html.unescape(ref)
            if re.match(r"(https?|mailto|data):|#|/q-circle/$", ref):
                continue
            if ".." in ref or not (out / ref.partition("#")[0]).is_file():
                missing.append((page.name, ref))
    assert not missing


def test_every_stylesheet_finds_its_files(out):
    sheets = list(out.rglob("*.css"))
    assert sheets
    for css in sheets:
        text = re.sub(r"/\*.*?\*/", "", css.read_text(), flags=re.S)
        for ref in bs.CSS_URL.findall(text):
            assert ref.startswith(("data:", "#")) or (css.parent / ref).is_file(), (css.name, ref)


def test_links_to_repo_files_lead_to_github(out):
    ships = (out / "ships.html").read_text()
    assert f'href="{bs.REPO}/blob/main/CLAUDE.md"' in ships


def test_only_the_404_page_has_a_base(out):
    assert '<base href="/q-circle/">' in (out / "404.html").read_text()
    assert not [p.name for p in out.glob("*.html") if p.name != "404.html" and "<base " in p.read_text()]


def test_repo_notes_stay_out(out):
    assert not list(out.rglob("README.md")) and not (out / "design/sources").exists()


def make_repo(root, body):
    (root / "site").mkdir(parents=True)
    (root / "site/index.html").write_text(body)
    return root


def test_a_missing_target_stops_the_build(tmp_path):
    root = make_repo(tmp_path / "r", '<a href="../gone.md">x</a>')
    with pytest.raises(SystemExit, match="gone.md"):
        bs.build(tmp_path / "out", root=root)


def test_a_folder_link_opens_the_folder_and_keeps_the_anchor(tmp_path):
    (tmp_path / "r/roles").mkdir(parents=True)
    root = make_repo(tmp_path / "r", '<a href="../roles/#top">x</a>')
    built = bs.build(tmp_path / "out", root=root, repo="https://example.org/r")
    assert 'href="https://example.org/r/tree/main/roles#top"' in (built / "index.html").read_text()


def test_a_folder_with_files_is_left_alone(tmp_path):
    (tmp_path / "keep.txt").write_text("mine")
    with pytest.raises(SystemExit, match="not empty"):
        bs.build(tmp_path)
    assert (tmp_path / "keep.txt").read_text() == "mine"


def test_base_needs_both_slashes():
    with pytest.raises(SystemExit):
        bs.main(["x", "--base", "q-circle"])
