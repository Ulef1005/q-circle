"""design/tokens/tokens.css is the neutral base, unchanged (scripts/tokens_base.py)."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(design):
    return subprocess.run([sys.executable, str(ROOT / "scripts/tokens_base.py"), "check", str(design)], capture_output=True, text=True)


def test_the_base_copy_is_unchanged():
    assert check(ROOT / "design").returncode == 0


def test_an_edited_copy_fails(tmp_path):
    (tmp_path / "tokens").mkdir()
    copy = tmp_path / "tokens/tokens.css"
    shutil.copy(ROOT / "design/tokens/tokens.css", copy)
    copy.write_text(copy.read_text() + "/* edited */\n")
    result = check(tmp_path)
    assert result.returncode == 1 and "edited" in result.stdout
