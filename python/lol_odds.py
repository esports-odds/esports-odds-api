"""Best League of Legends match winner prices, and their margin, with the esports-odds API."""

import json
import os
import time
import urllib.parse
import urllib.request

API = os.environ.get("ESODDS_API", "https://api.esports-odds.com/v1")
KEY = os.environ.get("ESODDS_KEY", "")


def get(path, **params):
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{API}{path}?{query}",
        headers={"X-API-Key": KEY, "User-Agent": "esports-odds-examples"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def best_prices(match_id):
    """{outcome: (price, bookmaker)} for the pre-match winner of the series."""
    odds = get(f"/matches/{match_id}/odds")
    best = {}
    for market in odds["markets"]:
        if (market["market_type"], market["period"], market["phase"]) != ("winner", "match", "prematch"):
            continue
        if any("draw" in book["outcomes"] for book in market["bookmakers"]):
            continue
        for book in market["bookmakers"]:
            for outcome, quote in book["outcomes"].items():
                if quote["price"] is None or quote["is_suspended"]:
                    continue
                if quote["price"] > best.get(outcome, (0, ""))[0]:
                    best[outcome] = (quote["price"], book["bookmaker"])
    return best


now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())  # leave out matches that have started
for match in get("/matches", game="lol", status="scheduled", limit=20, **{"from": now}):
    best = best_prices(match["id"])
    if not {"team1", "team2"} <= best.keys():
        continue
    margin = 1 / best["team1"][0] + 1 / best["team2"][0] - 1
    print(match["scheduled_at"], match["team1"]["name"], "vs", match["team2"]["name"])
    for side in ("team1", "team2"):
        price, book = best[side]
        print(f"  {match[side]['name']:<24} {price:>6.2f}  {book}")
    print(f"  margin at best prices: {margin:+.1%}")
