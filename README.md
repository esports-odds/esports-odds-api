# esports-odds examples

Code examples for the [esports-odds API](https://esports-odds.com): pre-match and live
betting odds for 30+ esports games (CS2, League of Legends, Dota 2, Valorant and more),
from bookmakers and prediction markets, matched across sources, with every price change we observe.

Each REST example is one file with no dependencies (`python/live_ws.py` uses
[`websockets`](https://pypi.org/project/websockets/) 14+: `pip install "websockets>=14"`). Set your key and run it:

```sh
export ESODDS_KEY=eo_...
python python/arbitrage_scanner.py cs2
```

| Example | What it does | Guide |
|---|---|---|
| [`python/arbitrage_scanner.py`](python/arbitrage_scanner.py) | Scans upcoming matches for arbitrage across bookmakers, with stakes and warnings | [Build an esports arbitrage scanner in Python](https://esports-odds.com/guides/esports-arbitrage-scanner-python) |
| [`python/closing_line.py`](python/closing_line.py) | First recorded and closing price of a match per book, or every observed price change as CSV | [Esports closing line value in Python](https://esports-odds.com/guides/esports-closing-line-python) |
| [`python/live_ws.py`](python/live_ws.py) | Streams live odds over WebSocket, with game/match filters, heartbeats and reconnects | [Stream live esports odds over WebSocket in Python](https://esports-odds.com/guides/live-esports-odds-websocket-python) |
| [`python/lol_odds.py`](python/lol_odds.py) | Best League of Legends match winner price across sources, and the margin | [League of Legends odds in Python](https://esports-odds.com/guides/lol-odds-api-python) |
| [`python/value_alerts.py`](python/value_alerts.py) | Watches upcoming matches and prints prices that stand out from the consensus | [Build an esports betting bot in Python](https://esports-odds.com/guides/esports-betting-bot-python) |
| [`javascript/best-prices.mjs`](javascript/best-prices.mjs) | Best price per outcome for the next matches of a game (Node 18+) | [Documentation](https://esports-odds.com/docs) |
| [`mcp/`](mcp/README.md) | Connect Claude, Cursor or VS Code to the esports-odds MCP server | [Esports odds in AI assistants](https://esports-odds.com/guides/esports-odds-mcp) |

## The API in three calls

```sh
curl "https://api.esports-odds.com/v1/matches?game=cs2" -H "X-API-Key: $ESODDS_KEY"
curl "https://api.esports-odds.com/v1/matches/48213/odds" -H "X-API-Key: $ESODDS_KEY"
curl "https://api.esports-odds.com/v1/matches/48213/odds/history?market_type=winner&period=match" \
  -H "X-API-Key: $ESODDS_KEY"
```

- Base URL: `https://api.esports-odds.com/v1`, key in the `X-API-Key` header
- OpenAPI: `https://api.esports-odds.com/openapi.json`
- Live WebSocket: `wss://api.esports-odds.com/v1/live/ws` (Pro plan, and beta keys)
- MCP server: `https://mcp.esports-odds.com/mcp` (Dev and Pro plans, and beta keys)
- Which plans are on sale: [pricing](https://esports-odds.com/#pricing)

The free plan covers CS2, LoL, Dota 2 and Valorant, with pre-match prices ten minutes late
and 30 requests a minute. It is enough to build and test the REST examples here. An arbitrage
scanner and the live WebSocket (`python/live_ws.py`) need real-time access (Pro, or a
free beta key).

esports-odds is a data service. It doesn't take bets, give tips or promote bookmakers.
Betting may be restricted where you live: check the law and each bookmaker's terms.

Documentation: https://esports-odds.com/docs · Contact: contact@esports-odds.com

MIT licence.
