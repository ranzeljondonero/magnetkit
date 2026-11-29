"""Refresh data.json for the Contract Winners magnet from USAspending.gov (free, no key).

    python magnets/contract-winners/build.py          # last 90 days, every state + DC
    python -m magnetkit build magnets/contract-winners/magnet.yaml

Keeps aggregates only (counts, totals, trades, agencies): no winner names end up in the page.
"""
from __future__ import annotations

import datetime
import json
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

API = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
DAYS = 90
MIN_AMOUNT = 1_000_000
HERE = Path(__file__).resolve().parent

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}
REGION = {  # US Census regions, used as the table filter
    **dict.fromkeys(["CT", "ME", "MA", "NH", "RI", "VT", "NJ", "NY", "PA"], "Northeast"),
    **dict.fromkeys(["IL", "IN", "MI", "OH", "WI", "IA", "KS", "MN", "MO", "NE", "ND", "SD"], "Midwest"),
    **dict.fromkeys(["DE", "DC", "FL", "GA", "MD", "NC", "SC", "VA", "WV", "AL", "KY", "MS", "TN", "AR", "LA",
                     "OK", "TX"], "South"),
    **dict.fromkeys(["AZ", "CO", "ID", "MT", "NV", "NM", "UT", "WY", "AK", "CA", "HI", "OR", "WA"], "West"),
}
TRADES = [  # (NAICS prefix, trade, sector) — longest useful prefix first
    ("238160", "Roofing", "Construction"), ("238210", "Electrical", "Construction"),
    ("238220", "Plumbing & HVAC", "Construction"), ("238910", "Site prep & excavation", "Construction"),
    ("2361", "Residential building", "Construction"), ("2362", "Commercial building", "Construction"),
    ("2371", "Utilities construction", "Construction"), ("2373", "Roads & bridges", "Construction"),
    ("23", "Other construction", "Construction"), ("3366", "Shipbuilding", "Manufacturing"),
    ("3364", "Aerospace parts", "Manufacturing"), ("311", "Food production", "Manufacturing"),
    ("31", "Manufacturing", "Manufacturing"), ("32", "Manufacturing", "Manufacturing"),
    ("33", "Manufacturing", "Manufacturing"), ("42", "Wholesale supply", "Supply & logistics"),
    ("48", "Transport & logistics", "Supply & logistics"), ("49", "Warehousing", "Supply & logistics"),
    ("5413", "Engineering", "Professional services"), ("5415", "IT services", "Professional services"),
    ("5416", "Consulting", "Professional services"), ("5417", "Research", "Professional services"),
    ("54", "Professional services", "Professional services"), ("5617", "Facilities & cleaning", "Facilities"),
    ("5612", "Facilities management", "Facilities"), ("561", "Support services", "Facilities"),
    ("562", "Environmental services", "Facilities"), ("62", "Health services", "Health"),
]
EXCLUDE_NAICS = re.compile(r"^(52|6113|622|813|92)")
AGENCY = [(r"corps of engineers", "Army Corps"), (r"army", "Army"), (r"navy", "Navy"), (r"air force", "Air Force"),
          (r"defense logistics", "DLA"), (r"veterans", "VA"), (r"general services", "GSA"),
          (r"homeland|emergency management|coast guard", "Homeland Security"), (r"interior|park service|land management", "Interior"),
          (r"agriculture|forest service", "USDA"), (r"health and human|institutes of health", "HHS"),
          (r"energy", "Energy"), (r"transportation|aviation", "Transportation"), (r"aeronautics", "NASA"),
          (r"social security", "Social Security"), (r"internal revenue", "IRS"), (r"defense", "Defense (other)")]


def trade(code: str) -> tuple[str, str]:
    return next(((t, s) for p, t, s in TRADES if code.startswith(p)), ("Other", "Other"))


def agency(name: str, sub: str) -> str:
    text = f"{sub} {name}".lower()
    found = next((a for pat, a in AGENCY if re.search(pat, text)), "")
    # anything unmapped keeps its own short name ("Department of State" -> "State"), so a mix of
    # small agencies never adds up into one fake "Other" winner
    return found or re.sub(r"^(U\.S\. )?Department of (the )?", "", name or "").strip() or "Other"


def fetch(state: str, start: datetime.date, end: datetime.date) -> list[dict]:
    rows, page = [], 1
    while page <= 10:
        body = {"filters": {"award_type_codes": ["A", "B", "C", "D"],
                            "time_period": [{"start_date": str(start), "end_date": str(end), "date_type": "new_awards_only"}],
                            "recipient_type_names": ["small_business"],
                            "recipient_locations": [{"country": "USA", "state": state}],
                            "award_amounts": [{"lower_bound": MIN_AMOUNT}]},
                "fields": ["Award ID", "Award Amount", "Base Obligation Date", "Awarding Agency",
                           "Awarding Sub Agency", "NAICS"],
                "sort": "Award Amount", "order": "desc", "limit": 100, "page": page}
        req = urllib.request.Request(API, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        for attempt in range(4):
            try:
                resp = json.loads(urllib.request.urlopen(req, timeout=90).read())
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 3:
                    raise RuntimeError(f"{state} page {page}: {e}") from e
                time.sleep(5 * (attempt + 1))
        rows += resp.get("results", [])
        if not resp.get("page_metadata", {}).get("hasNext"):
            break
        page += 1
    return rows


def main() -> int:
    end = datetime.date.today()
    start = end - datetime.timedelta(days=DAYS)
    by_state, trades, sectors = {}, defaultdict(lambda: [0, 0.0, ""]), Counter()
    for code, name in STATES.items():
        awards = [r for r in fetch(code, start, end)
                  if (r.get("Base Obligation Date") or "") <= str(end)
                  and not EXCLUDE_NAICS.match(str((r.get("NAICS") or {}).get("code") or ""))]
        t_count, a_count = Counter(), Counter()
        for r in awards:
            t, s = trade(str((r.get("NAICS") or {}).get("code") or ""))
            t_count[t] += 1
            a_count[agency(r.get("Awarding Agency") or "", r.get("Awarding Sub Agency") or "")] += 1
            trades[t][0] += 1
            trades[t][1] += float(r.get("Award Amount") or 0)
            trades[t][2] = s
            sectors[s] += 1
        total = sum(float(r.get("Award Amount") or 0) for r in awards)
        by_state[code] = {"state": name, "region": REGION[code], "awards": len(awards), "total_m": round(total / 1e6, 1),
                          "top_trade": t_count.most_common(1)[0][0] if awards else "–",
                          "top_agency": a_count.most_common(1)[0][0] if awards else "–",
                          "latest": max((r.get("Base Obligation Date") or "")[:10] for r in awards) if awards else "–"}
        print(f"  {code}: {len(awards)} awards, {total / 1e6:,.1f}M", flush=True)

    states = sorted(by_state.values(), key=lambda r: -r["awards"])
    trade_rows = sorted(({"trade": t, "sector": s, "awards": n, "total_m": round(v / 1e6, 1)}
                         for t, (n, v, s) in trades.items()), key=lambda r: -r["awards"])
    data = {"built": str(end), "window_start": str(start), "window_end": str(end), "days": DAYS,
            "states": states, "trades": trade_rows,
            "totals": {"awards": sum(r["awards"] for r in states),
                       "total_m": round(sum(r["total_m"] for r in states)),
                       "states_with_awards": sum(1 for r in states if r["awards"]),
                       "top_sector": sectors.most_common(1)[0][0] if sectors else "–"}}
    (HERE / "data.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote data.json: {data['totals']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
