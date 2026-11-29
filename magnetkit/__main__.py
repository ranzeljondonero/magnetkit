"""MagnetKit command line.

    python -m magnetkit build magnets/cold-email-readiness/magnet.yaml
    python -m magnetkit build-all          # every magnets/*/magnet.yaml -> docs/, plus the gallery page
    python -m magnetkit new my-market      # start a new magnet from the starter template
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

import yaml

from . import render

ROOT = Path(__file__).resolve().parent.parent
STARTER = """title: "Your lead magnet title"
description: "One sentence for link previews."
brand: {name: "Your Brand"}
theme: {accent: "#2f6f5e", accent_text: "#245a4c", accent_light: "#7cc4ae"}
hero:
  eyebrow: "For {{role|owners}} in {{area|your area}}"
  title: "The headline: the result they want"
  sub: "One or two sentences on what this page gives them."
tabs:
  - label: Overview
    blocks:
      - type: features
        heading: What's inside
        items:
          - {icon: target, title: "First thing", body: "Why it matters."}
          - {icon: chart, title: "Second thing", body: "Why it matters."}
  - label: Checklist
    blocks:
      - type: checklist
        id: ready
        items:
          - {text: "A thing to check", why: "What goes wrong if you skip it."}
"""


def build_all(log=print) -> list[Path]:
    built = []
    for src in sorted((ROOT / "magnets").glob("*/magnet.yaml")):
        built.append(render.build(src))
        log(f"  {src.parent.name} -> {built[-1].relative_to(ROOT)}")
    gallery(built)
    return built


def gallery(pages: list[Path]) -> Path:
    """docs/index.html: the GitHub Pages landing page listing every demo."""
    cards = ""
    for p in pages:
        m = yaml.safe_load((ROOT / "magnets" / p.parent.name / "magnet.yaml").read_text(encoding="utf-8"))
        eyebrow = re.sub(r"\{\{[a-z_]+\|([^}]*)\}\}", r"\1", m.get("hero", {}).get("eyebrow", "Demo"))  # show the fallback
        cards += (f'<a class="card" href="{p.parent.name}/" style="text-decoration:none">'
                  f'<div class="eyebrow">{html.escape(eyebrow)}</div>'
                  f'<h3>{html.escape(m["title"])}</h3><p>{html.escape(m.get("description", ""))}</p></a>')
    page = render.render({
        "title": "MagnetKit demos",
        "description": "Interactive single-file lead magnets built with MagnetKit.",
        "brand": {"name": "MagnetKit"},
        "nav_cta": {"label": "Source on GitHub", "url": "https://github.com/ranzeljondonero/magnetkit"},
        "hero": {"eyebrow": "Live demos", "title": "Lead magnets people actually open",
                 "sub": "Each one is a single HTML file built from one YAML file. Try the tabs, the checklist and the "
                        "calculator, then add **?firm=YourCompany** to any link to see the personalisation."},
        "tabs": [{"label": "Demos", "blocks": [{"type": "text", "body": "Pick a demo:"}]}],
    })
    page = page.replace("<p>Pick a demo:</p>", f'<div class="grid">{cards}</div>')
    out = ROOT / "docs" / "index.html"
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("")
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="magnetkit", description="YAML in, single-file interactive lead magnet out.")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build one magnet")
    b.add_argument("source")
    b.add_argument("--out")
    sub.add_parser("build-all", help="build every magnet and the gallery into docs/")
    n = sub.add_parser("new", help="start a new magnet")
    n.add_argument("name")
    a = p.parse_args(argv)

    try:
        if a.cmd == "build":
            print(render.build(a.source, a.out))
        elif a.cmd == "build-all":
            build_all()
        else:
            d = ROOT / "magnets" / render.slug(a.name)
            if d.exists():
                print(f"{d} already exists")
                return 1
            d.mkdir(parents=True)
            (d / "magnet.yaml").write_text(STARTER, encoding="utf-8")
            print(f"created {d / 'magnet.yaml'}. Edit it, then: python -m magnetkit build {d / 'magnet.yaml'}")
    except render.MagnetError as e:
        print(f"error: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
