"""Find arbitrage on upcoming esports matches with the esports-odds API.

An arbitrage is a market where the best price of every outcome, each at a different
bookmaker, adds up to an implied probability under 100 %: backing every outcome returns
more than the stakes whatever the result.

    ESODDS_KEY=eo_... python arbitrage_scanner.py cs2

Standard library only (Python 3.10+). Docs: https://esports-odds.com/docs
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.esports-odds.com/v1"
KEY = os.environ.get("ESODDS_KEY", "")
PER_MINUTE = int(os.environ.get("ESODDS_PER_MINUTE", "30"))  # your plan's rate limit
SUSPECT = 0.10  # a return above 10 % is almost always a wrong match or market: check by hand
BANKROLL = 100.0


def get(path, **params):
    """GET an API path as JSON, waiting and retrying when the rate limit is hit."""
    query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    url = f"{API}{path}" + (f"?{query}" if query else "")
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
            time.sleep(60 / PER_MINUTE)  # stay under the limit


def best_prices(market):
    """Best open price per outcome, only from books that price every outcome.

    A book that leaves out an outcome (a draw, say) may settle the market under other
    rules, so it is not mixed with the others."""
    outcomes = sorted(set().union(*(b["outcomes"] for b in market["bookmakers"])))
    best = {}
    for book in market["bookmakers"]:
        prices = {o: book["outcomes"].get(o) for o in outcomes}
        if any(p is None or p["price"] is None or p["is_suspended"] for p in prices.values()):
            continue
        for o, p in prices.items():
            if o not in best or p["price"] > best[o][0]:
                best[o] = (p["price"], book["bookmaker"])
    return best if len(best) >= 2 and len(best) == len(outcomes) else None


def arbitrage(market, groups):
    """The arbitrage in one market, or None. `groups` maps a book to its price group."""
    line = market["line"]
    if line is not None and (line * 4) % 2 == 1:
        return None  # quarter lines (-0.25, 2.75) settle half won, half refunded: skip
    best = best_prices(market)
    if best is None:
        return None
    total = sum(1 / price for price, _ in best.values())
    if total >= 1:
        return None
    ret = 1 / total - 1
    stakes = {o: round(BANKROLL / price / total, 2) for o, (price, _) in best.items()}
    warnings = []
    if ret > SUSPECT:
        warnings.append("return too high: check the match and the market")
    if len({groups.get(book, book) for _, book in best.values()}) == 1:
        warnings.append("every leg from one price feed")
    if line is not None and line == int(line):
        warnings.append("whole line: a push refunds both legs")
    return {"return": ret, "best": best, "stakes": stakes, "warnings": warnings}


def scan(game=None, limit=100):
    groups = {b["slug"]: b["price_group"] or b["slug"] for b in get("/status")}
    found = []
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())  # leave out matches that have started
    for match in get("/matches", game=game, limit=limit, **{"from": now}):
        if match["independent_sources"] < 2 or match["status"] != "scheduled":
            continue
        odds = get(f"/matches/{match['id']}/odds", phase="prematch")
        for market in odds["markets"]:
            arb = arbitrage(market, groups)
            if arb:
                found.append((match, market, arb))
    return sorted(found, key=lambda f: -f[2]["return"])


def main():
    if not KEY:
        sys.exit("Set ESODDS_KEY to your API key.")
    game = sys.argv[1] if len(sys.argv) > 1 else None
    found = scan(game)
    for match, market, arb in found:
        line = "" if market["line"] is None else f" {market['line']:+g}"
        print(f"{match['scheduled_at'][:16]}  {match['team1']['name']} vs {match['team2']['name']}"
              f"  {market['market_type']} {market['period']}{line}  +{arb['return']:.2%}")
        for outcome, (price, book) in arb["best"].items():
            print(f"    {outcome:<6} {price:>6.2f} at {book:<14} stake {arb['stakes'][outcome]:.2f}")
        for w in arb["warnings"]:
            print(f"    ! {w}")
    print(f"{len(found)} arbitrage(s) found.")


if __name__ == "__main__":
    main()
