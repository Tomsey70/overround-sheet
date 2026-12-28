"""guide_page.py - evergreen explainer page with today's measured numbers.
Reads today.json (written by multibook_day.py) and writes what-is-overround.html.
Usage: python3 _src/guide_page.py
"""
import json, os

SUB = ("https://script.google.com/macros/s/AKfycby1I6eZUoHCXvy79e3xTUCYLJnuG7Zf8iX1HGPFcs2G1uibrckki0JHTJreyU0xLX-h/exec")


def main():
    try:
        d = json.load(open("today.json", encoding="utf-8"))
    except Exception:
        d = {"date": "", "races": []}
    rs = [r for r in d.get("races", []) if r.get("median_book_overround_pct")]
    meds = sorted(r["median_book_overround_pct"] for r in rs)
    med = meds[len(meds) // 2] if meds else None
    worst = max(rs, key=lambda r: r["median_book_overround_pct"]) if rs else None
    run_txt = ""
    if med and worst:
        run_txt = (f"<p>Measured on {d['date']} over {len(rs)} races, the median bookmaker's odds added up to "
                   f"<b>{med:.1f}%</b> — {med - 100:.1f} points above a fair book, about {100 - 10000 / med:.0f}% of every pound staked. "
                   f"The widest was <b>{worst['meeting']} {worst['time']}</b> at "
                   f"<b>{worst['median_book_overround_pct']:.1f}%</b>, about "
                   f"{100 - 10000 / worst['median_book_overround_pct']:.0f}% of every pound staked. "
                   f"<a href='bookmakers.html'>Every bookmaker's average</a> is on its own page.</p>")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>What is overround in horse racing? The bookmaker's margin, explained with real numbers</title>
<meta name="description" content="Overround is how much a bookmaker's odds add up to above 100%. A 110% book keeps about 9% of everything staked. Explained with live UK race prices, a worked example and a free calculator.">
<style>body{{font:16px/1.65 system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;color:#111}}
table{{border-collapse:collapse}}td,th{{padding:.3rem .6rem;border-bottom:1px solid #ddd;text-align:right}}
th:first-child,td:first-child{{text-align:left}}small{{color:#555}}</style></head><body>
<h1>What is overround in horse racing?</h1>
<p><b>Overround is the percentage a bookmaker's odds add up to.</b> A fair book adds up to 100%.
Anything above 100% is the bookmaker's margin: the slice they keep whatever happens in the race.</p>
<p>Add the implied probabilities of every runner: 1 / decimal odds, times 100. If the six runners in a
race price at 2.0, 4.0, 6.0, 8.0, 12.0 and 25.0, those add up to 116.5%. The overround is 116.5%, and
about 14.2% of every pound staked is the bookmaker's edge.</p>
{run_txt}
<h2>Why it matters more than the odds you look at</h2>
<p>Two bookmakers can both look generous on the favourite and still be miles apart overall. One prices
the whole race at 108%, another at 125%. Over a season the second one costs you about a fifth of every
stake, win or lose. The same logic applies to each-way, football and tennis markets: the overround is the
price of playing.</p>
<h2>How to work out any race yourself</h2>
<p>Use the <a href="calculator.html">free overround calculator</a>: paste the prices, press one button,
see the margin. Or open today's <a href="best-price.html">best prices across every bookmaker</a>, where
each race shows the median book and the best price available.</p>
<h2>Where the lowest margins are</h2>
<p><a href="bookmakers.html">Which bookmaker takes the least?</a> ranks every UK bookmaker by the median
margin on the same races. Betting exchanges sit near 100% because they charge commission on winnings
instead. For daily numbers by email, free, use the form below.</p>
<p><a href="./">Full overround sheet</a> &middot; <a href="best-price.html">Today's best prices</a> &middot;
<a href="bookmakers.html">Bookmaker ranking</a> &middot; <a href="calculator.html">Calculator</a></p>
<form method=get action="{SUB}" target=_blank>
  <input type=hidden name=a value=subscribe>
  <input type=email name=email placeholder="you@example.com" required>
  <button type=submit>Send me the daily card by email</button></form>
<p><small>Odds are those shown on Oddschecker each morning. No signup needed for anything on this site.</small></p>
</body></html>"""
    open("what-is-overround.html", "w", encoding="utf-8").write(html)
    print("what-is-overround.html written", "median", med)


if __name__ == "__main__":
    main()
