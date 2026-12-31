"""Watch upcoming esports matches and print the prices that stand out from the consensus.

For each match, every independent price feed gives a win probability once its margin is
removed. A price stands out when it pays more than the median of the *other* feeds says it
should. The script prints an alert. It never places a bet.

    ESODDS_KEY=eo_... python value_alerts.py dota2

Standard library only (Python 3.10+). Docs: https://esports-odds.com/docs
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from statistics import median

API = "https://api.esports-odds.com/v1"
KEY = os.environ.get("ESODDS_KEY", "")
MIN_EDGE = 0.03     # alert from 3 % above the consensus
SUSPECT = 0.10      # above 10 %, assume an error until you have checked by hand
MIN_OTHERS = 3      # independent feeds needed to call it a consensus
MAX_MATCHES = 20    # one request each
EVERY = 20 * 60     # seconds between two rounds: about 1,600 requests a day, under the Free limit


def get(path, **params):
    """GET an API path as JSON, waiting and retrying when the rate limit is hit."""
    url = f"{API}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, headers={"X-API-Key": KEY, "User-Agent": "esports-odds-examples"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 60))
        finally:
            time.sleep(2)  # 30 requests a minute at most


def usable_prices(market):
    """{book: (price team 1, price team 2)}, only for books with both sides open and fresh."""
    prices = {}
    for book in market["bookmakers"]:
        sides = [book["outcomes"].get(o) for o in ("team1", "team2")]
        if all(s and s["price"] and not s["is_suspended"] and not s["stale"] for s in sides):
            prices[book["bookmaker"]] = (sides[0]["price"], sides[1]["price"])
    return prices


def fair_probability(odds_1, odds_2):
    """Win probability of team 1, with the bookmaker margin removed."""
    a, b = 1 / odds_1, 1 / odds_2
    return a / (a + b)


def standouts(prices, groups):
    """Prices that beat the consensus of the other feeds: [(edge, side, price, book, feeds)]."""
    by_feed = {}  # books that resell one feed share a price group: they get one vote
    for book, odds in prices.items():
        by_feed.setdefault(groups.get(book, book), []).append(fair_probability(*odds))
    fair = {feed: median(values) for feed, values in by_feed.items()}

    found = []
    for book, odds in prices.items():
        others = [p for feed, p in fair.items() if feed != groups.get(book, book)]
        if len(others) < MIN_OTHERS:
            continue
        p = median(others)
        for side, price, chance in ((0, odds[0], p), (1, odds[1], 1 - p)):
            edge = price * chance - 1
            if edge >= MIN_EDGE:
                found.append((edge, side, price, book, len(others)))
    return sorted(found, reverse=True)


def check(game, seen):
    groups = {b["slug"]: b["price_group"] or b["slug"] for b in get("/status")}
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())  # leave out matches that have started
    for match in get("/matches", game=game, limit=MAX_MATCHES, **{"from": now}):
        if match["status"] != "scheduled" or match["independent_sources"] <= MIN_OTHERS:
            continue
        for market in get(f"/matches/{match['id']}/odds", phase="prematch")["markets"]:
            if (market["market_type"], market["period"]) != ("winner", "match"):
                continue
            if "draw" in market["best"]:
                continue  # three outcomes: the two-way formula does not apply
            for edge, side, price, book, feeds in standouts(usable_prices(market), groups):
                if (match["id"], side, book, price) in seen:
                    continue
                seen.add((match["id"], side, book, price))
                teams = (match["team1"]["name"], match["team2"]["name"])
                note = "  <- probably an error, check it" if edge > SUSPECT else ""
                print(f"{match['scheduled_at'][:16]}  {teams[0]} vs {teams[1]}: {teams[side]} at "
                      f"{price:.2f} ({book}), {edge:+.1%} vs {feeds} other feeds{note}", flush=True)


def main():
    if not KEY:
        sys.exit("Set ESODDS_KEY to your API key.")
    seen = set()
    while True:
        check(sys.argv[1] if len(sys.argv) > 1 else "cs2", seen)
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
