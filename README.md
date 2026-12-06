# esports-odds examples

Code examples for the [esports-odds API](https://esports-odds.com): pre-match and live
betting odds for 30+ esports games (CS2, League of Legends, Dota 2, Valorant and more),
from bookmakers and prediction markets, matched across sources, with every price change.

Each example is one file with no dependencies. Set your key and run it:

```sh
export ESODDS_KEY=eo_...
python python/arbitrage_scanner.py cs2
```

| Example | What it does | Guide |
|---|---|---|
| [`python/arbitrage_scanner.py`](python/arbitrage_scanner.py) | Scans upcoming matches for arbitrage across bookmakers, with stakes and warnings | [Build an esports arbitrage scanner in Python](https://esports-odds.com/guides/esports-arbitrage-scanner-python) |
| [`python/closing_line.py`](python/closing_line.py) | Opening and closing price of a match on every book, or every price change as CSV | [Esports closing line value in Python](https://esports-odds.com/guides/esports-closing-line-python) |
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
- Live WebSocket: `wss://api.esports-odds.com/v1/live/ws` (Pro and Stream plans)
- MCP server: `https://mcp.esports-odds.com/mcp` (paid plans, from Dev)

The free plan covers CS2, LoL, Dota 2 and Valorant, with pre-match prices ten minutes late
and 30 requests a minute. It is enough to build and test every example here. An arbitrage
scanner needs real-time prices (Pro) to be of use: a ten-minute-old arbitrage is usually gone.

esports-odds is a data service. It doesn't take bets, give tips or promote bookmakers.
Betting may be restricted where you live: check the law and each bookmaker's terms.

Documentation: https://esports-odds.com/docs · Contact: contact@esports-odds.com

MIT licence.
