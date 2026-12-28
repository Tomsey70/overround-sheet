"""oc_race.py URL - best-price overround for one Oddschecker race page (Camoufox).

Prints each runner's book count + best price, the best-price overround and the
median-book overround. JSON to stdout. Run with C:/Python314/python.
"""
import json, sys
from camoufox.sync_api import Camoufox

JS = r"""() => {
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


def dec(o):
    o = o.strip().upper()
    if o == "EVS":
        return 2.0
    if "/" in o:
        a, b = o.split("/")
        return float(a) / float(b) + 1.0
    return float(o)


def main(url):
    with Camoufox(headless=True, humanize=True, os=("windows" if sys.platform.startswith("win") else "linux"), i_know_what_im_doing=True) as b:
        p = b.new_page()
        p.goto(url, wait_until="domcontentloaded", timeout=60000)
        title = p.title()
        for _ in range(9):
            p.wait_for_timeout(5000)
            title = p.title()
            if "Just a moment" not in title and "Attention Required" not in title:
                if p.evaluate("document.querySelectorAll('tr.diff-row').length") > 0:
                    break
        rows = p.evaluate(JS)
    if not rows:
        print(json.dumps({"title": title, "runners": 0, "error": "no priced rows"}))
        return
    per_book = {}
    for r in rows:
        for k, v in r["book"].items():
            per_book.setdefault(k, {})[r["name"]] = dec(v)
    full = {k: v for k, v in per_book.items() if len(v) == len(rows)}
    exch = {"BF", "MA"}
    best_sum, best = 0.0, []
    fixed_sum = 0.0
    for r in rows:
        prices = {k: dec(v) for k, v in r["book"].items()}
        top = max(prices, key=prices.get)
        best_sum += 1.0 / prices[top]
        fx = {k: v for k, v in prices.items() if k not in exch}
        if fx:
            fixed_sum += 1.0 / max(fx.values())
        best.append({"runner": r["name"], "books": len(prices), "best": round(prices[top], 2), "book": top})
    med = sorted(((sum(1.0 / x for x in v.values()), k) for k, v in per_book.items()), key=lambda t: t[0])
    per_book_pct = {k: round(sum(1.0 / x for x in v.values()) * 100, 1) for k, v in per_book.items()}
    out = {"title": title, "runners": len(rows),
           "books_pricing_this_race": {k: len(v) for k, v in per_book.items()},
           "books_pricing_all_runners": sorted(full),
           "best_overround_pct": round(best_sum * 100, 1),
           "best_fixed_odds_overround_pct": round(fixed_sum * 100, 1),
           "median_book_overround_pct": round(med[len(med) // 2][0] * 100, 1) if med else None,
           "median_book": med[len(med) // 2][1] if med else None,
           "per_book_overround_pct": per_book_pct,
           "priced": best}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: oc_race.py URL")
    main(sys.argv[1])
