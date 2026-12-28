"""books_page.py - which bookmaker actually costs least, from every multibook-*.json.

Writes bookmakers.html: one row per bookmaker, average total overround across every
race and day collected so far. Usage: python3 _src/books_page.py  (run from repo root)
"""
import glob, json, os, statistics as st

EXCHANGES = {"BF", "MA"}


def main():
    books = {}   # code -> {name, margins}
    dates = []
    races = 0
    for f in sorted(glob.glob("multibook-*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        brands = d.get("brands") or {}
        n = 0
        for r in d.get("races", []):
            pb = r.get("per_book_pct")
            if not pb:
                continue
            n += 1
            for k, m in pb.items():
                e = books.setdefault(k, {"name": brands.get(k) or k, "m": []})
                e["name"] = brands.get(k) or e["name"]
                e["m"].append(m)
        if n:
            dates.append(d.get("date", f))
            races += n
    if not books:
        print("no per_book data yet - nothing written")
        return
    rows = []
    for k, e in books.items():
        if k in EXCHANGES or len(e["m"]) < 3:
            continue
        rows.append((st.median(e["m"]), k, e["name"], len(e["m"]), e["m"]))
    rows.sort()
    if len(rows) < 3:
        print("too little per_book data - nothing written")
        return
    body = "\n".join(
        f"<tr><td>{i}</td><td>{name}</td><td class=num>{med:.1f}%</td>"
        f"<td class=num>{100 - 10000 / med:.1f}%</td><td class=num>{n}</td></tr>"
        for i, (med, k, name, n, _) in enumerate(rows, 1))
    first, last = rows[0], rows[-1]
    day_txt = f"{min(dates)} to {max(dates)}" if len(dates) > 1 else dates[0]
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which bookmaker takes the least? Overround by bookmaker, {day_txt}</title>
<meta name="description" content="Average overround for every UK bookmaker, measured race by race from the odds each one offers. {first[2]} priced tightest at {first[0]:.1f}%, {last[2]} widest at {last[0]:.1f}%.">
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem;color:#111}}
table{{border-collapse:collapse;width:100%}}.num{{text-align:right}}
th,td{{padding:.35rem .5rem;border-bottom:1px solid #ddd}}
small{{color:#555}}</style></head><body>
<h1>Which bookmaker takes the least?</h1>
<p>Every bookmaker prices a race so the odds add up to more than 100%: that excess is the house edge.
This table is the median total overround each bookmaker offered, measured on {races} races
({day_txt}) from the odds shown on Oddschecker. Lower is better for you.
<b>{first[2]}</b> was tightest at <b>{first[0]:.1f}%</b> (keeps {100 - 10000 / first[0]:.1f}% of everything staked);
<b>{last[2]}</b> widest at {last[0]:.1f}% (keeps {100 - 10000 / last[0]:.1f}%).</p>
<table><thead><tr><th>#</th><th>Bookmaker</th><th class=num>Median overround</th>
<th class=num>Keeps</th><th class=num>Races</th></tr></thead>
<tbody>{body}</tbody></table>
<p><small>A 100% book is fair. 110% keeps about 9% of everything staked; 120% keeps about 17%.
Only one bookmaker's price per runner is counted here; the best price across all books is on the
<a href="best-price.html">daily card</a>. Exchange prices (Betfair, Matchbook) are excluded.</small></p>
<p><a href="./">Full sheet</a> &middot; <a href="best-price.html">Today's best prices</a> &middot; <a href="calculator.html">Overround calculator</a></p>
<form method=get action="https://script.google.com/macros/s/AKfycby1I6eZUoHCXvy79e3xTUCYLJnuG7Zf8iX1HGPFcs2G1uibrckki0JHTJreyU0xLX-h/exec" target=_blank>
  <input type=hidden name=a value=subscribe>
  <input type=email name=email placeholder="you@example.com" required>
  <button type=submit>Send me the daily card by email</button>
</form>
</body></html>"""
    open("bookmakers.html", "w", encoding="utf-8").write(html)
    print(f"bookmakers.html: {len(rows)} books, {races} races, tightest {first[2]} {first[0]:.1f}%")


if __name__ == "__main__":
    main()
