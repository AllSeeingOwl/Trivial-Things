"""Every app links to its source code, as the AGPL expects of software used over a network."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = "https://github.com/AllSeeingOwl/Trivial-Things"
# The other Flask apps get the link from the shared bar (test_portal_nav.py checks they use it).
PAGES = [
    "shared/portal_nav/_portal_nav.html",
    "portal/index.html",
    "ashwga/index.html",
    "crossover_size_converter/index.html",
    "right-here-right-now/src/components/Header.tsx",
    "whovian_degrees/src/App.jsx",
    "whovian_degrees/static/js/app.js",
]


def test_every_app_links_to_its_source():
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        assert f'"{SOURCE}"' in text, page
        assert "Source code" in text, page
