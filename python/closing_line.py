"""First recorded and closing prices of an esports match, per bookmaker, with the esports-odds API.

The first price we recorded for a book stands for its opening line; its last open pre-match
price is its closing line. Comparing the price you took with the closing line (closing line value)
is the usual way to tell whether bets beat the market.

    ESODDS_KEY=eo_... python closing_line.py 48213            # match winner
    ESODDS_KEY=eo_... python closing_line.py 48213 --csv > changes.csv

Standard library only (Python 3.10+). Docs: https://esports-odds.com/docs
"""

import csv
import json
import os
import sys
import urllib.parse
import urllib.request

API = "https://api.esports-odds.com/v1"
KEY = os.environ.get("ESODDS_KEY", "")
PAGE = 10_000  # the most rows one request returns


def get(path, **params):
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    req = urllib.request.Request(f"{API}{path}?{query}",
                                 headers={"X-API-Key": KEY, "User-Agent": "esports-odds-examples"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def history(match_id, market_type="winner", period="match", line=None):
    """Every pre-match price change of one market, oldest first, all pages."""
    rows, offset = [], 0
    while True:
        page = get(f"/matches/{match_id}/odds/history", market_type=market_type, period=period,
                   line=line, phase="prematch", limit=PAGE, offset=offset)
        rows += page
        if len(page) < PAGE:
            return rows
        offset += PAGE


def open_close(rows):
    """{(bookmaker, outcome): (opening price, closing price)}; a suspension is skipped."""
    lines = {}
    for row in rows:
        if row["price"] is None or row["is_suspended"]:
            continue
        key = (row["bookmaker"], row["outcome"])
        opening = lines.get(key, (row["price"], None))[0]
        lines[key] = (opening, row["price"])
    return lines


def main():
    if not KEY or len(sys.argv) < 2:
        sys.exit("Usage: ESODDS_KEY=eo_... python closing_line.py MATCH_ID [--csv]")
    rows = history(int(sys.argv[1]))
    if "--csv" in sys.argv:
        out = csv.DictWriter(sys.stdout, fieldnames=["time", "bookmaker", "outcome", "price",
                                                     "is_suspended"], extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)
        return
    print(f"{'bookmaker':<14} {'outcome':<7} {'open':>6} {'close':>6} {'move':>7}")
    for (book, outcome), (opening, closing) in sorted(open_close(rows).items()):
        print(f"{book:<14} {outcome:<7} {opening:>6.2f} {closing:>6.2f} {closing / opening - 1:>+7.1%}")


if __name__ == "__main__":
    main()
