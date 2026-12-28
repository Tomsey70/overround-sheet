#!/usr/bin/env python3
"""Daily overround sheet: scrape Sporting Life racecards, rank UK+Irish races by
bookmaker overround, write site/index.html + site/overround-<date>.csv.

Runs in GitHub Actions (no browser, stdlib only). Usage: python3 build.py [outdir]
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import pathlib
import re
import sys
import urllib.request

BASE = "https://www.sportinglife.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"}
HERE = pathlib.Path(__file__).resolve().parent
SITE = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "site"
COUNTRIES = {"ENG", "Eire"}
THREADS = 8


def get(url):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


def page_props(url):
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', get(url), re.S)
    return json.loads(m.group(1))["props"]["pageProps"]


def decimal(price):
    """'5/2' -> 3.5, 'evens' -> 2.0, None if not a price."""
    if not price:
        return None
    p = price.strip().lower()
    if p in ("evs", "evens"):
        return 2.0
    m = re.match(r"^(\d+)/(\d+)$", p)
    if not m:
        return None
    n, d = int(m.group(1)), int(m.group(2))
    return 1 + n / d if d else None


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def race_overround(rides):
    # non-runners still carry odds and would double-count — only RUNNER counts
    rides = [r for r in rides if r.get("ride_status") == "RUNNER"]
    prices = [decimal((r.get("betting") or {}).get("current_odds")) for r in rides]
    if len(prices) < 3 or any(p is None for p in prices):
        return None, 0
    ov = (sum(1 / p for p in prices) - 1) * 100
    if ov < 0:  # card priced under 100% = runners missing from SL's card, not a real edge
        return None, 0
    return ov, len(prices)


def main():
    props = page_props(f"{BASE}/racing/racecards")
    meetings = props.get("meetings") or []
    day = meetings[0]["meeting_summary"]["date"] if meetings else None
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    if day != today:
        sys.exit(f"racecard page is dated {day}, not {today} — no cards published yet")

    jobs = []
    for m in meetings:
        course = m["meeting_summary"]["course"]
        if course["country"]["short_name"] not in COUNTRIES:
            continue
        for r in m["races"]:
            if r.get("hidden"):
                continue
            rid = r["race_summary_reference"]["id"]
            url = f"{BASE}/racing/racecards/{day}/{slug(course['name'])}/racecard/{rid}/x"
            jobs.append((course["name"], r.get("time") or r.get("off_time"), url))

    def work(job):
        meeting, time, url = job
        try:
            race = page_props(url)["race"]
        except Exception as e:  # one bad card shouldn't kill the sheet
            print(f"skip {url}: {e}", file=sys.stderr)
            return None
        ov, n = race_overround(race.get("rides") or [])
        if ov is None:
            return None
        return (ov, time, meeting, n, url)

    with cf.ThreadPoolExecutor(THREADS) as ex:
        rows = [r for r in ex.map(work, jobs) if r]
    if not rows:
        sys.exit("no priced races found — not publishing")
    rows.sort(key=lambda r: (-r[0], r[1] or ""))

    d = dt.date.fromisoformat(day)
    date_long = f"{d.day} {d:%B %Y}"
    date_short = f"{d.day} {d:%b %Y}"
    med = sorted(r[0] for r in rows)[len(rows) // 2]

    def tr(r):
        ov = r[0]
        cls = "bad" if ov >= 40 else "mid" if ov >= 20 else "good"
        return f"<tr class='{cls}'><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td><b>{ov:.1f}%</b></td></tr>"

    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    page = (tpl.replace("{{DATE_LONG}}", date_long).replace("{{N}}", str(len(rows)))
               .replace("{{ROWS}}", "\n".join(tr(r) for r in rows))
               .replace("{{DATE_SHORT}}", date_short).replace("{{MEDIAN}}", f"{med:.1f}%"))
    assert "{{" not in page, "unfilled template marker"
    (SITE / "index.html").write_text(page, encoding="utf-8")

    csv = ["time,meeting,runners,overround_pct,url"]
    csv += [f"{r[1]},{r[2]},{r[3]},{r[0]:.1f},{r[4]}" for r in rows]
    (SITE / f"overround-{day}.csv").write_text("\n".join(csv) + "\n", encoding="utf-8")

    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    (SITE / "sitemap.xml").write_text(re.sub(r"<lastmod>[\d-]+</lastmod>", f"<lastmod>{day}</lastmod>", sm), encoding="utf-8")
    print(f"{day}: {len(rows)} races, median {med:.1f}%, worst {rows[0][0]:.1f}% ({rows[0][2]} {rows[0][1]})")


if __name__ == "__main__":
    main()
