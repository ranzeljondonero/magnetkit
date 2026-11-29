![MagnetKit: write the content, get an interactive lead magnet. Write YAML, build, one HTML file, send the link. Built in: tabs, checklists, calculators, filterable tables and personalised links. Live demos: federal contracts, 2,998 wins worth 12.6B; Cold Email Readiness, a 25-point check.](assets/banner.png)

# MagnetKit

**Write the content, get an interactive lead magnet.**

MagnetKit turns one simple text file (YAML: a tidy, indented list anyone can read) into one self-contained HTML page (tabs, checklists, calculators, filterable data tables, copy-ready templates) to send prospects instead of a PDF. Add `?firm=Acme` to the link and the page personalises itself.

![tests](https://github.com/ranzeljondonero/magnetkit/actions/workflows/tests.yml/badge.svg)

### 👉 [See the live demos](https://ranzeljondonero.github.io/magnetkit/)

| Demo | What it shows |
|---|---|
| [**Who's winning federal work near you**](https://ranzeljondonero.github.io/magnetkit/contract-winners/?firm=Acme%20Supply) | Real USAspending.gov data: 90 days of 1M+ contracts won by small businesses, filterable by state, region and trade. Refreshed by one script. |
| [**Cold Email Readiness**](https://ranzeljondonero.github.io/magnetkit/cold-email-readiness/?firm=Brightpath&name=Maria&area=Leeds) | A 25-point pre-send checklist with saved progress, a reply-to-meetings calculator, and first-line templates that fill in from the link. |

## Why I built this

A PDF says "we made this for everyone". An interactive page with real data, a working checklist and a table you can filter reads like research done for you, and prospects actually open it, click around and forward it.

I was building these by hand for each campaign, and each one meant copying the last page and editing HTML. MagnetKit makes the content one YAML file and the page a build output: the design, accessibility, mobile layout, dark mode and interactivity come for free, and a new lead magnet is a writing job, not a coding job.

## How it works

```yaml
title: "Is this list ready to send?"
hero:
  eyebrow: "For {{firm|your team}}"          # ?firm=Brightpath fills this in
  title: "Is this list ready to send?"
tabs:
  - label: The check
    blocks:
      - type: checklist
        items:
          - {text: "Every variable has a fallback", why: "No row ever reads 'Hi ,'."}
  - label: The numbers
    blocks:
      - type: calculator
        inputs:  [{var: contacts, label: "Contacts", value: 3000}, {var: reply, label: "Reply rate (%)", value: 3}]
        outputs: [{label: "Replies", formula: "contacts * reply / 100"}]
```

```bash
pip install -e .
python -m magnetkit new my-market                          # starter YAML
python -m magnetkit build magnets/my-market/magnet.yaml    # -> docs/my-market/index.html
python -m magnetkit build-all                              # every magnet + the gallery page
```

**11 block types:** `text`, `features`, `stats`, `checklist`, `table`, `calculator`, `steps`, `faq`, `templates`, `callout`, `cta`.

**Live data:** put a `data.json` next to the YAML. Tables read rows from it (`rows_from: states`) and any text can use `$[totals.awards|comma]`, `$[totals.total_m|billions]` or `$[window_end|date]`. The contract-winners demo has a `build.py` that refreshes its data from USAspending in one command.

## What's built in

- **One file, nothing to host but HTML.** Inline CSS and JS, no framework. Google Fonts is the only external request. Works double-clicked or on any static host. These demos are on GitHub Pages.
- **Personalised links.** `{{firm|your team}}` shows the fallback until the link carries `?firm=…`. Values are inserted as text, never HTML.
- **Safe by default.** Every string is HTML-escaped. Links must be `https://`, `mailto:` or `#`. Calculator formulas may only use their own inputs and arithmetic. Theme values are sanitised.
- **Accessible.** Real tab semantics with arrow-key navigation, labelled inputs, live regions for changing numbers, and visible focus.
- **Mobile and dark mode.** Tested at phone width with no sideways scroll. Follows the reader's light or dark setting.
- **Swappable theme.** Every colour is a token. Set `theme: {accent: "#0f766e"}` in the YAML and the whole page follows.
- **Checklist progress is saved** in the reader's browser. Tabs are linkable (`#the-numbers`), and printing shows every tab.

## Project layout

```
magnetkit/
  render.py     YAML → HTML, block renderers, validation, data tokens
  theme.css     the design system, all colours as tokens, dark mode
  runtime.js    tabs, personalisation, checklist, table filters, calculators, copy buttons
magnets/        one folder per lead magnet: magnet.yaml (+ data.json, build.py)
docs/           build output, served by GitHub Pages
tests/          rendering, escaping, formula safety, data tokens, demo builds
```

## Part of

- **[ColdStack](https://github.com/ranzeljondonero/coldstack)**: its lead-magnet skill decides what goes on the page; MagnetKit renders it.
- **[PublicPulse](https://github.com/ranzeljondonero/publicpulse)**: the signal pipeline behind the contract-winners data.
- **[DeepFill](https://github.com/ranzeljondonero/deepfill)**: personalisation for the emails that link to these pages.

## License

MIT
