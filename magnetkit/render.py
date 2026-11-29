"""Render a lead magnet from one YAML file into one self-contained HTML file.

The YAML is the source of truth; the HTML is a build output. Edit the YAML, rebuild, never hand-edit the HTML.
Everything a reader sees is HTML-escaped. The only markup allowed in text is **bold**, [links](https://...)
and personalisation tokens: {{firm|your team}} shows "your team" unless the link carries ?firm=Acme.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
THEME_KEYS = {"accent": "--accent", "accent_ink": "--accent-ink", "accent_text": "--accent-text",
              "accent_light": "--accent-light", "bg": "--bg", "surface": "--surface", "ink": "--ink",
              "font": "--font"}
BLOCK_TYPES = {"text", "features", "stats", "checklist", "table", "calculator", "steps", "faq", "templates",
               "callout", "cta"}
ICONS = {  # 24px outline icons
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "shield": '<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/>',
    "map": '<path d="m9 4-6 2v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5"/>'
             '<path d="M16 4.5a3.5 3.5 0 0 1 0 7M18.5 14.8c1.6.9 2.6 2.6 3 5.2"/>',
    "spark": '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
}
_SAFE_URL = re.compile(r"^(https?://|mailto:|#)", re.I)
_SLUG = re.compile(r"[^a-z0-9]+")


class MagnetError(ValueError):
    pass


# ----------------------------------------------------------------------------- text

def inline(text) -> str:
    """Escape, then allow **bold**, [label](url) and {{param|fallback}}."""
    s = html.escape(str(text if text is not None else ""), quote=True)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

    def link(m):
        label, url = m.group(1), html.unescape(m.group(2))
        if not _SAFE_URL.match(url):
            return label
        ext = "" if url.startswith("#") else ' target="_blank" rel="noopener"'
        return f'<a href="{html.escape(url, quote=True)}"{ext}>{label}</a>'
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    s = re.sub(r"\{\{([a-z_]{1,30})\|([^}]*)\}\}", r'<span data-p="\1">\2</span>', s)
    return s


def paragraphs(text) -> str:
    return "".join(f"<p>{inline(p.strip())}</p>" for p in str(text or "").split("\n\n") if p.strip())


def slug(s) -> str:
    return _SLUG.sub("-", str(s).lower()).strip("-")


def attr(s) -> str:
    """Filter column name for data-* attributes: letters and digits only, so JS dataset keys match exactly."""
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def icon(name) -> str:
    body = ICONS.get(name or "", ICONS["spark"])
    return (f'<span class="icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{body}</svg></span>')


# ----------------------------------------------------------------------------- blocks

def b_text(b, _):
    head = f'<div class="eyebrow">{inline(b["eyebrow"])}</div>' if b.get("eyebrow") else ""
    head += f'<h2>{inline(b["heading"])}</h2>' if b.get("heading") else ""
    return head + paragraphs(b.get("body"))


def _intro(b):
    out = f'<div class="eyebrow">{inline(b["eyebrow"])}</div>' if b.get("eyebrow") else ""
    out += f'<h2>{inline(b["heading"])}</h2>' if b.get("heading") else ""
    return out + (paragraphs(b["intro"]) if b.get("intro") else "")


def b_features(b, _):
    cards = "".join(f'<div class="card">{icon(i.get("icon"))}<h3>{inline(i["title"])}</h3>'
                    f'<p>{inline(i.get("body", ""))}</p></div>' for i in b["items"])
    return _intro(b) + f'<div class="grid">{cards}</div>'


def b_stats(b, _):
    cards = "".join(
        f'<div class="card stat"><div class="num">{inline(i["num"])}</div><div class="label">{inline(i["label"])}</div>'
        + (f'<div class="note">{inline(i["note"])}</div>' if i.get("note") else "") + "</div>" for i in b["items"])
    return _intro(b) + f'<div class="grid">{cards}</div>'


def b_checklist(b, _):
    cid = slug(b.get("id", "checklist"))
    groups = b.get("groups") or [{"title": "", "items": b["items"]}]
    body, n = "", 0
    for g in groups:
        body += f'<div class="check-group">' + (f'<h3>{inline(g["title"])}</h3>' if g.get("title") else "")
        for it in g["items"]:
            n += 1
            item = it if isinstance(it, dict) else {"text": it}
            why = f'<span class="why">{inline(item["why"])}</span>' if item.get("why") else ""
            body += (f'<label class="check" for="{cid}-{n}"><input type="checkbox" id="{cid}-{n}">'
                     f'<span>{inline(item["text"])}{why}</span></label>')
        body += "</div>"
    bar = ('<div class="progress-head"><span>Your progress</span><span class="progress-count">0 of 0</span></div>'
           '<div class="progress-track"><div class="progress-fill"></div></div>')
    return _intro(b) + f'<div data-checklist="{cid}">{bar}{body}</div>'


def b_table(b, data):
    cols = b["columns"]
    rows = b.get("rows")
    if rows is None and b.get("rows_from"):
        rows = data.get(b["rows_from"])
        if rows is None:
            raise MagnetError(f"table rows_from '{b['rows_from']}' not found in the magnet's data file")
    rows = rows or []
    filters = ""
    for c in cols:
        if c.get("filter"):
            vals = sorted({str(r.get(c["key"], "")) for r in rows if r.get(c["key"]) not in (None, "")})
            btns = f'<button class="filter-btn" type="button" data-col="{attr(c["key"])}" data-val="*" aria-pressed="true">All</button>'
            btns += "".join(f'<button class="filter-btn" type="button" data-col="{attr(c["key"])}" data-val="{html.escape(v, quote=True)}" aria-pressed="false">{inline(v)}</button>' for v in vals)
            filters += btns
    search = '<input class="search" type="search" placeholder="Search…" aria-label="Search the table">' if b.get("search", True) else ""
    head = "".join(f'<th{" class=num" if c.get("num") else ""} scope="col">{inline(c["label"])}</th>' for c in cols)
    body = ""
    for r in rows:
        attrs = "".join(f' data-{attr(c["key"])}="{html.escape(str(r.get(c["key"], "")), quote=True)}"'
                        for c in cols if c.get("filter"))
        cells = "".join(f'<td{" class=num" if c.get("num") else ""}>{inline(_fmt(r.get(c["key"], ""), c))}</td>' for c in cols)
        body += f"<tr{attrs}>{cells}</tr>"
    note = f'<p class="source-note">{inline(b["note"])}</p>' if b.get("note") else ""
    return (_intro(b) + f'<div data-table><div class="filters">{filters}{search}</div>'
            f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            f'<div class="table-count" aria-live="polite"></div></div>{note}')


def _fmt(v, col):
    if col.get("num") and isinstance(v, (int, float)):
        return f"{v:,.{col.get('decimals', 0)}f}"
    return v


def b_calculator(b, _):
    names = {i["var"] for i in b["inputs"]}
    for i in b["inputs"]:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,30}", i["var"]):
            raise MagnetError(f"calculator input name '{i['var']}' must be lower_snake_case")
    for o in b["outputs"]:  # formulas may only use input names, numbers and arithmetic
        words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", o["formula"])) - {"Math", "round", "min", "max", "ceil", "floor"}
        if words - names or re.search(r"[^\w\s.+\-*/(),<>=?:]", o["formula"]):
            raise MagnetError(f"formula '{o['formula']}' may only use inputs {sorted(names)} and arithmetic")
    ins = "".join(
        f'<div><label for="calc-{i["var"]}">{inline(i["label"])}</label>'
        f'<input id="calc-{i["var"]}" type="number" inputmode="decimal" data-var="{i["var"]}" value="{i.get("value", 0)}" step="{i.get("step", "any")}" min="0">'
        + (f'<div class="hint">{inline(i["hint"])}</div>' if i.get("hint") else "") + "</div>" for i in b["inputs"])
    outs = "".join(
        f'<div class="card stat"><div class="num" aria-live="polite" data-formula="{html.escape(o["formula"], quote=True)}"'
        f' data-prefix="{html.escape(o.get("prefix", ""), quote=True)}" data-suffix="{html.escape(o.get("suffix", ""), quote=True)}"'
        f' data-decimals="{int(o.get("decimals", 0))}">–</div><div class="label">{inline(o["label"])}</div>'
        + (f'<div class="note">{inline(o["note"])}</div>' if o.get("note") else "") + "</div>" for o in b["outputs"])
    return _intro(b) + f'<div class="calc" data-calc><div>{ins}</div><div class="calc-out">{outs}</div></div>'


def b_steps(b, _):
    items = "".join(f'<li><h3>{inline(i["title"])}</h3>{paragraphs(i.get("body", ""))}</li>' for i in b["items"])
    return _intro(b) + f'<ol class="steps">{items}</ol>'


def b_faq(b, _):
    return _intro(b) + "".join(f'<details><summary>{inline(i["q"])}</summary>{paragraphs(i["a"])}</details>'
                               for i in b["items"])


def b_templates(b, _):
    return _intro(b) + "".join(
        f'<div class="template"><div class="eyebrow">{inline(i["label"])}</div><button class="copy-btn" type="button">Copy</button>'
        f'<pre>{inline(i["text"])}</pre></div>' for i in b["items"])


def b_callout(b, _):
    tone = " warn" if b.get("tone") == "warn" else ""
    return f'<div class="callout{tone}">{paragraphs(b["body"])}</div>'


def b_cta(b, _):
    btn = b.get("button") or {}
    url = btn.get("url", "#")
    if not _SAFE_URL.match(url):
        raise MagnetError(f"cta url '{url}' must start with https://, mailto: or #")
    return (f'<div class="cta-block"><h2>{inline(b["heading"])}</h2>{paragraphs(b.get("body", ""))}'
            f'<a class="cta-btn" href="{html.escape(url, quote=True)}">{inline(btn.get("label", "Get in touch"))} →</a></div>')


RENDER = {k: globals()[f"b_{k}"] for k in BLOCK_TYPES}


# ----------------------------------------------------------------------------- page

def validate(m: dict) -> None:
    for key in ("title", "hero", "tabs"):
        if key not in m:
            raise MagnetError(f"magnet is missing '{key}'")
    seen = set()
    for t in m["tabs"]:
        tid = slug(t.get("id") or t["label"])
        if tid in seen:
            raise MagnetError(f"duplicate tab id '{tid}'")
        seen.add(tid)
        for b in t.get("blocks", []):
            if b.get("type") not in BLOCK_TYPES:
                raise MagnetError(f"tab '{tid}': unknown block type {b.get('type')!r}; use one of {sorted(BLOCK_TYPES)}")


_DATA_TOKEN = re.compile(r"\$\[([a-z0-9_.]+)(?:\|([a-z]+))?\]")


def fill_data(value, data: dict):
    """Replace $[totals.awards] (optionally $[x|comma], $[x|billions], $[x|date]) in every string of the magnet."""
    if isinstance(value, dict):
        return {k: fill_data(v, data) for k, v in value.items()}
    if isinstance(value, list):
        return [fill_data(v, data) for v in value]
    if not isinstance(value, str):
        return value

    def sub(m):
        cur = data
        for part in m.group(1).split("."):
            if not isinstance(cur, dict) or part not in cur:
                raise MagnetError(f"$[{m.group(1)}] not found in the magnet's data file")
            cur = cur[part]
        fmt = m.group(2)
        if fmt == "comma":
            return f"{cur:,}"
        if fmt == "billions":
            return f"{cur / 1000:.1f}B"
        if fmt == "date":
            import datetime
            return datetime.date.fromisoformat(str(cur)).strftime("%-d %b %Y")
        return str(cur)
    return _DATA_TOKEN.sub(sub, value)


def render(m: dict, data: dict | None = None) -> str:
    data = data or {}
    m = fill_data(m, data)
    validate(m)
    theme = m.get("theme") or {}
    tokens = "".join(f"{THEME_KEYS[k]}:{v};" for k, v in theme.items() if k in THEME_KEYS and re.fullmatch(r"[#\w\s,.\"'()%-]+", str(v)))
    css = (HERE / "theme.css").read_text(encoding="utf-8") + (f"\n:root{{{tokens}}}" if tokens else "")
    js = (HERE / "runtime.js").read_text(encoding="utf-8")
    font = theme.get("font_url", "https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap")
    if not font.startswith("https://fonts.googleapis.com/"):
        raise MagnetError("font_url must be a Google Fonts URL (the page's only external request)")

    brand = m.get("brand") or {}
    hero = m["hero"]
    nav_cta = m.get("nav_cta")
    nav = (f'<a class="nav-cta" href="{html.escape(nav_cta["url"], quote=True)}">{inline(nav_cta["label"])}</a>'
           if nav_cta and _SAFE_URL.match(nav_cta.get("url", "")) else "")
    tabs, panels = "", ""
    for t in m["tabs"]:
        tid = slug(t.get("id") or t["label"])
        tabs += (f'<button class="tab-btn" type="button" role="tab" id="tab-{tid}" data-tab="{tid}" '
                 f'aria-controls="panel-{tid}" aria-selected="false">{inline(t["label"])}</button>')
        blocks = "".join(f'<section class="block">{RENDER[b["type"]](b, data)}</section>' for b in t.get("blocks", []))
        panels += (f'<div class="tab-panel" role="tabpanel" id="panel-{tid}" aria-labelledby="tab-{tid}" hidden>'
                   f'<div class="wrap">{blocks}</div></div>')
    tabbar = (f'<nav class="tabbar" aria-label="Sections"><div class="wrap" role="tablist">{tabs}</div></nav>'
              if len(m["tabs"]) > 1 else "")
    sources = " · ".join(f'<a href="{html.escape(s["url"], quote=True)}" target="_blank" rel="noopener">{inline(s["label"])}</a>'
                         for s in m.get("sources", []) if _SAFE_URL.match(s.get("url", "")))
    footer = paragraphs(m.get("footer", "")) + (f"<p>Sources: {sources}</p>" if sources else "")

    return f"""<!doctype html>
<html lang="{html.escape(m.get('lang', 'en'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(m['title'])}</title>
<meta name="description" content="{html.escape(m.get('description', ''), quote=True)}">
<meta property="og:title" content="{html.escape(m['title'], quote=True)}">
<meta property="og:description" content="{html.escape(m.get('description', ''), quote=True)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="{html.escape(font, quote=True)}">
<style>{css}</style>
</head>
<body>
<header class="navbar"><div class="wrap"><span class="brand"><span class="mark" aria-hidden="true"></span>{inline(brand.get('name', ''))}</span>{nav}</div></header>
<section class="hero"><div class="wrap">
{f'<div class="eyebrow">{inline(hero["eyebrow"])}</div>' if hero.get('eyebrow') else ''}
<h1>{inline(hero['title'])}</h1>
{f'<p class="sub">{inline(hero["sub"])}</p>' if hero.get('sub') else ''}
{f'<p class="position">{inline(hero["position"])}</p>' if hero.get('position') else ''}
{f'<p class="meta">{inline(hero["meta"])}</p>' if hero.get('meta') else ''}
</div></section>
{tabbar}
<main>{panels}</main>
<footer class="lm-footer"><div class="wrap">{footer}<p>Built with <a href="https://github.com/ranzeljondonero/magnetkit" target="_blank" rel="noopener">MagnetKit</a>.</p></div></footer>
<script>{js}</script>
</body>
</html>
"""


def build(source: str | Path, out: str | Path | None = None) -> Path:
    """magnets/<name>/magnet.yaml (+ optional data.json beside it) -> docs/<name>/index.html."""
    source = Path(source)
    m = yaml.safe_load(source.read_text(encoding="utf-8"))
    data_file = source.with_name("data.json")
    data = json.loads(data_file.read_text(encoding="utf-8")) if data_file.exists() else {}
    out = Path(out) if out else source.parent.parent.parent / "docs" / source.parent.name / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(m, data), encoding="utf-8")
    return out
