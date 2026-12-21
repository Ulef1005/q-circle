"""The 404 page (website): the chimney, the second motif of the logo.

python3 notfound.py <out> <design-dir>
  <out> = <design>/screens: writes 26-not-found/<theme>.html and <theme>-1280.html plus 404.css, and site/404.html;
  else a flat scratch build beside copies of tokens/, fonts/, components/ and screens/.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import logo  # noqa: E402
import textpage as T  # noqa: E402

NAME, FRAME, TITLE = "404", "26-not-found", "Page not found"
CSS = """
.nf{display:grid;grid-template-columns:var(--qc-split) 1fr}
.nf-pic{padding:32px 16px;border-right:var(--qc-stroke) solid var(--tw-divider-strong)}
.nf-pic svg{display:block;width:100%;max-width:320px;height:auto}
.nf-say{padding:32px 24px;align-self:end}
.nf-say h1{font-size:var(--tw-fs-display);line-height:var(--tw-lh-display);margin-bottom:12px}
@media (max-width:600px){
 .nf{grid-template-columns:1fr}.nf-pic{border-right:0;border-bottom:var(--qc-stroke) solid var(--tw-divider-strong)}.nf-pic svg{max-width:200px}
 .nf-say{padding:24px 16px}.nf-say h1{font-size:var(--tw-fs-h1);line-height:var(--tw-lh-h1)}
}
"""
LINKS = []


def page():
    return ('<section class="nf"><div class="nf-pic">' + logo.chimney("var(--qc-logo-ring)", "var(--qc-logo-leg)")
            + '</div><div class="nf-say"><h1>This page went up in smoke</h1>'
            + '<p class="lead">There is nothing at this address. The site map lists every page there is.</p>'
            + T.links(("Site map", "map.html"), ("Home", "index.html"), primary=True) + '</div></section>')


if __name__ == "__main__":
    T.main(sys.modules[__name__], *sys.argv[1:3])
