"""multibook_day.py - best-price overround across every bookmaker, for today's card.

Reads overround-<date>.csv (built by build.py from Sporting Life), turns each
race into an Oddschecker race page, reads the odds grid and scores it.

Writes  multibook-<date>.json  and  best-price.html .
Usage: python3 multibook_day.py [LIMIT]   (LIMIT=0 -> all races)
"""
import csv, glob, json, os, re, sys, time

from camoufox.sync_api import Camoufox

EXCHANGES = {"BF", "MA"}

RACE_JS = r"""() => {
  const rows = [...document.querySelectorAll('tr.diff-row')].map(tr => {
    const a = tr.querySelector('a[href*="/horse-racing/"], a');
    const name = a ? a.innerText.trim().replace(/\s+/g, ' ') : '';
    const book = {};
    for (const td of tr.querySelectorAll('td[data-bk]')) {
      const o = (td.getAttribute('data-o') || '').trim();
      if (!o || /^(SP|N\/A|-)$/i.test(o)) continue;
      book[td.getAttribute('data-bk')] = o;
    }
    return {name, book};
  });
  return rows.filter(r => r.name && Object.keys(r.book).length);
}"""


BRANDS_JS = r"""() => {
  const o = {};
  document.querySelectorAll('[data-bk] img[alt]').forEach(i => {
    const k = i.closest('[data-bk]').getAttribute('data-bk');
    if (k && !o[k]) o[k] = i.getAttribute('alt');
  });
  return o;
}"""


def dec(o):
    o = o.strip().upper()
    if o == "EVS":
        return 2.0
    if "/" in o:
        a, b = o.split("/")
        return float(a) / float(b) + 1.0
    return float(o)


def score(rows):
    per_book = {}
    for r in rows:
        for k, v in r["book"].items():
            per_book.setdefault(k, {})[r["name"]] = dec(v)
    best = fixed = 0.0
    for r in rows:
        prices = {k: dec(v) for k, v in r["book"].items()}
        best += 1.0 / max(prices.values())
        fx = [v for k, v in prices.items() if k not in EXCHANGES]
        if fx:
            fixed += 1.0 / max(fx)
    margins = sorted((sum(1.0 / x for x in v.values()), k) for k, v in per_book.items())
    mid = margins[len(margins) // 2]
    return {
        "per_book_pct": {k: round(m * 100, 1) for m, k in margins},
        "runners": len(rows),
        "books": len(per_book),
        "best_overround_pct": round(best * 100, 1),
        "best_fixed_overround_pct": round(fixed * 100, 1),
        "median_book_overround_pct": round(mid[0] * 100, 1),
        "median_book": mid[1],
    }


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def main(limit=0):
    csvs = sorted(glob.glob("overround-*.csv"))
    if not csvs:
        sys.exit("no overround-*.csv")
    src = csvs[-1]
    day = re.search(r"(\d{4}-\d{2}-\d{2})", src).group(1)
    races = list(csv.DictReader(open(src, encoding="utf-8")))
    races = [r for r in races if r.get("time") and r.get("meeting")]
    if limit:
        races = races[:limit]
    out_path = f"multibook-{day}.json"
    out = {"date": day, "source": src, "races": [], "brands": {}}
    brands = out["brands"]
    plat = "windows" if sys.platform.startswith("win") else "linux"
    with Camoufox(headless=True, humanize=True, os=plat, i_know_what_im_doing=True) as b:
        page = b.new_page()
        for i, r in enumerate(races, 1):
            url = f"https://www.oddschecker.com/horse-racing/{slug(r['meeting'])}/{r['time']}/winner"
            rec = {"meeting": r["meeting"], "time": r["time"], "url": url,
                   # build.py stores the margin (overround - 100), these columns are totals
                   "sl_overround_pct": round(float(r["overround_pct"]) + 100, 1) if r.get("overround_pct") else None}
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                title = page.title()
                for _ in range(6):
                    page.wait_for_timeout(4000)
                    title = page.title()
                    if "Just a moment" not in title and "Attention Required" not in title:
                        if page.evaluate("document.querySelectorAll('tr.diff-row').length") > 0:
                            break
                rows = page.evaluate(RACE_JS)
                for k, v in page.evaluate(BRANDS_JS).items():
                    brands.setdefault(k, v)
                if not rows:  # Cloudflare interstitial won the race -> one reload
                    page.reload(wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(12000)
                    rows = page.evaluate(RACE_JS)
                if not rows:
                    rec["error"] = f"no rows ({title[:40]})"
                else:
                    rec.update(score(rows))
                rec["title"] = title
                print(i, r["meeting"], r["time"], rec.get("runners"), rec.get("books"),
                      rec.get("best_overround_pct"), rec.get("best_fixed_overround_pct"),
                      rec.get("median_book_overround_pct"), rec.get("error", ""), flush=True)
            except Exception as e:
                rec["error"] = str(e)[:200]
                print(i, r["meeting"], r["time"], "ERR", str(e)[:120], flush=True)
            out["races"].append(rec)
            if i % 5 == 0:
                json.dump(out, open(out_path, "w", encoding="utf-8"), indent=1)
    json.dump(out, open(out_path, "w", encoding="utf-8"), indent=1)
    write_page(out, day)
    slim = {"date": day, "races": [
        {k: r[k] for k in ("meeting", "time", "runners", "books", "best_overround_pct",
                           "median_book_overround_pct", "sl_overround_pct") if k in r}
        for r in out["races"] if "best_overround_pct" in r]}
    json.dump(slim, open("today.json", "w", encoding="utf-8"), indent=1)
    print("wrote", out_path, len(out["races"]), flush=True)


def write_page(out, day):
    rows = [r for r in out["races"] if "best_overround_pct" in r]
    body = "\n".join(
        f"<tr><td>{r['time']}</td><td>{r['meeting']}</td><td>{r['runners']}</td><td>{r['books']}</td>"
        f"<td>{r['best_overround_pct']}</td><td>{r['best_fixed_overround_pct']}</td>"
        f"<td>{r['median_book_overround_pct']}</td><td>{r['sl_overround_pct']}</td></tr>"
        for r in rows)
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Best-price overround across bookmakers - {day}</title>
<meta name="description" content="Every race on the card, priced at the best odds available across all bookmakers Oddschecker lists.">
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#111}}
table{{border-collapse:collapse;width:100%}}.num{{text-align:right}}
th,td{{padding:.35rem .5rem;border-bottom:1px solid #ddd}}.num{{text-align:right}}
.bad{{color:#b00}}.good{{color:#070}}</style></head><body>
<h1>Best-price overround &mdash; {day}</h1>
<p>Best odds available on each runner across every bookmaker Oddschecker lists. Every column is total
overround: 100% is a fair book, 120% means the book keeps about 17% of everything staked
(100 - 10000/overround). <b>Best (all books)</b> includes Betfair/Matchbook exchange prices;
<b>best fixed-odds</b> excludes them; <b>median book</b> is the typical single bookmaker;
<b>SL</b> is the Sporting Life card's own overround.</p>
<table><thead><tr><th>Time</th><th>Meeting</th><th class="num">Runners</th><th class="num">Books</th>
<th class="num">Best (all)</th><th class="num">Best fixed</th><th class="num">Median book</th><th class="num">SL</th></tr></thead>
<tbody>{body}</tbody></table>
<p><a href="./">Full sheet</a> &middot; <a href="bookmakers.html">Bookmaker ranking</a> &middot; <a href="calculator.html">Overround calculator</a></p>
<form method=get action="https://script.google.com/macros/s/AKfycby1I6eZUoHCXvy79e3xTUCYLJnuG7Zf8iX1HGPFcs2G1uibrckki0JHTJreyU0xLX-h/exec" target=_blank>
  <input type=hidden name=a value=subscribe>
  <input type=email name=email placeholder="you@example.com" required>
  <button type=submit>Send me this by email each morning</button>
</form>
</body></html>"""
    open("best-price.html", "w", encoding="utf-8").write(html)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
