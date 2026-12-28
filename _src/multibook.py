"""multibook.py - best-price overround across every bookmaker Oddschecker lists.

Opens the Oddschecker horse-racing index, collects today's race URLs, and for
each one reads the odds grid (td[data-bk], price in data-o) and computes:
  - best-price overround (all books, incl. exchanges BF/MA)
  - best-price overround using fixed-odds books only
  - median single-book overround and which book that is
  - per-book overround

Usage: python multibook.py OUT.json [LIMIT]   (LIMIT=0 -> every race)
"""
import json, os, re, sys, time

from camoufox.sync_api import Camoufox

INDEX = "https://www.oddschecker.com/horse-racing"
EXCHANGES = {"BF", "MA"}

LINK_JS = r"""() => [...document.querySelectorAll('a[href]')]
  .map(a => a.getAttribute('href'))
  .filter(h => /^\/horse-racing\/(\d{4}-\d{2}-\d{2}-)?[a-z0-9-]+\/[0-9]{2}:[0-9]{2}\/winner$/.test(h))"""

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
        fx = {k: v for k, v in prices.items() if k not in EXCHANGES}
        if fx:
            fixed += 1.0 / max(fx.values())
    margins = sorted((sum(1.0 / x for x in v.values()), k) for k, v in per_book.items())
    mid = margins[len(margins) // 2]
    return {
        "runners": len(rows),
        "books": len(per_book),
        "best_overround_pct": round(best * 100, 1),
        "best_fixed_overround_pct": round(fixed * 100, 1),
        "median_book_overround_pct": round(mid[0] * 100, 1),
        "median_book": mid[1],
        "per_book_overround_pct": {k: round(s * 100, 1) for s, k in margins},
    }


def main(out_path, limit=0):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    plat = "windows" if sys.platform.startswith("win") else "linux"
    with Camoufox(headless=True, humanize=True, os=plat, i_know_what_im_doing=True) as b:
        ctx = b.new_context()
        page = ctx.new_page()
        page.goto(INDEX, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(9000)
        links = sorted(set(page.evaluate(LINK_JS)))
        only = [s.strip() for s in os.environ.get("ONLY_SLUGS", "").split(",") if s.strip()]
        if only:
            links = [h for h in links if any(f"-{s}/" in h or f"/{s}/" in h for s in only)]
        if limit:
            links = links[:limit]
        print(f"races found {len(links)}", flush=True)
        out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "races": []}
        for i, h in enumerate(links, 1):
            url = "https://www.oddschecker.com" + h
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=90000)
                page.wait_for_timeout(8000)
                rows = page.evaluate(RACE_JS)
                if not rows:
                    out["races"].append({"url": url, "error": "no rows"})
                    print(i, h, "no rows", flush=True)
                    continue
                s = score(rows)
                s["url"] = url
                s["title"] = page.title()
                out["races"].append(s)
                print(i, h, s["runners"], s["books"], s["best_overround_pct"],
                      s["best_fixed_overround_pct"], s["median_book_overround_pct"], flush=True)
            except Exception as e:
                out["races"].append({"url": url, "error": str(e)[:200]})
                print(i, h, "ERR", str(e)[:120], flush=True)
            if i % 5 == 0:
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(out, f, indent=1)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        print("wrote", out_path, len(out["races"]), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: multibook.py OUT.json [LIMIT]")
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
