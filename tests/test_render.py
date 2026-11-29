import json
import re
from pathlib import Path

import pytest
import yaml

from magnetkit import render

ROOT = Path(__file__).resolve().parent.parent


def minimal(**extra):
    m = {"title": "T", "hero": {"title": "Hello"}, "tabs": [{"label": "One", "blocks": []}]}
    m.update(extra)
    return m


def test_text_is_escaped():
    page = render.render(minimal(hero={"title": "<script>alert(1)</script>"}))
    assert "<script>alert(1)</script>" not in page.split("<script>")[0]
    assert "&lt;script&gt;" in page


def test_inline_markup_bold_links_and_tokens():
    assert render.inline("**big** win") == "<strong>big</strong> win"
    assert 'href="https://x.example"' in render.inline("[site](https://x.example)")
    assert "javascript" not in render.inline("[bad](javascript:alert(1))")      # unsafe links become plain text
    assert render.inline("Hi {{firm|your team}}") == 'Hi <span data-p="firm">your team</span>'


def test_unknown_block_type_is_a_clear_error():
    with pytest.raises(render.MagnetError, match="unknown block type"):
        render.render(minimal(tabs=[{"label": "A", "blocks": [{"type": "carousel"}]}]))


def test_duplicate_tabs_rejected():
    with pytest.raises(render.MagnetError, match="duplicate tab"):
        render.render(minimal(tabs=[{"label": "A"}, {"label": "A"}]))


def test_calculator_formulas_are_restricted():
    calc = {"type": "calculator", "inputs": [{"var": "n", "label": "N"}],
            "outputs": [{"label": "x", "formula": "n * 2"}]}
    assert 'data-formula="n * 2"' in render.render(minimal(tabs=[{"label": "A", "blocks": [calc]}]))
    for bad in ["fetch('x')", "n.constructor", "window.location", "n; alert(1)"]:
        calc["outputs"][0]["formula"] = bad
        with pytest.raises(render.MagnetError):
            render.render(minimal(tabs=[{"label": "A", "blocks": [calc]}]))


def test_data_tokens_fill_from_data_file():
    m = minimal(hero={"title": "$[totals.awards|comma] wins worth $[totals.total_m|billions] since $[start|date]"})
    page = render.render(m, {"totals": {"awards": 2998, "total_m": 12623}, "start": "2026-08-31"})
    assert "2,998 wins worth 12.6B since 31 Aug 2026" in page
    with pytest.raises(render.MagnetError, match="not found"):
        render.render(minimal(hero={"title": "$[missing]"}), {})


def test_table_filters_match_row_attributes():
    table = {"type": "table", "rows": [{"region": "South", "n": 3}, {"region": "West", "n": 1}],
             "columns": [{"key": "region", "label": "Region", "filter": True}, {"key": "n", "label": "N", "num": True}]}
    page = render.render(minimal(tabs=[{"label": "A", "blocks": [table]}]))
    assert 'data-col="region" data-val="South"' in page
    assert '<tr data-region="South">' in page


def test_theme_tokens_are_sanitised():
    page = render.render(minimal(theme={"accent": "#123456", "ink": "red;}body{display:none"}))
    assert "--accent:#123456;" in page
    assert "display:none" not in page


def test_only_google_fonts_allowed():
    with pytest.raises(render.MagnetError, match="Google Fonts"):
        render.render(minimal(theme={"font_url": "https://evil.example/font.css"}))


@pytest.mark.parametrize("name", ["cold-email-readiness", "contract-winners"])
def test_demo_magnets_build(tmp_path, name):
    out = render.build(ROOT / "magnets" / name / "magnet.yaml", tmp_path / "index.html")
    page = out.read_text()
    assert "$[" not in page and "[placeholder]" not in page
    assert page.count('role="tabpanel"') >= 4
    # one self-contained file: the only external request is Google Fonts
    external = set(re.findall(r'(?:src|href)="(https?://[^/"]+)', page.split("<body>")[0]))
    assert external <= {"https://fonts.googleapis.com"}


def test_contract_winners_data_has_no_recipient_names():
    data = json.loads((ROOT / "magnets" / "contract-winners" / "data.json").read_text())
    assert set(data["states"][0]) == {"state", "region", "awards", "total_m", "top_trade", "top_agency", "latest"}
    assert "recipient" not in json.dumps(data).lower()


def test_starter_template_renders():
    from magnetkit.__main__ import STARTER
    assert "<h1>" in render.render(yaml.safe_load(STARTER))
