# esports-odds in AI assistants (MCP)

The hosted MCP server lets an assistant read esports odds: games, matches, current prices
on every source, price history and live odds. It is part of the Dev and Pro plans and of
beta keys; [esports-odds.com](https://esports-odds.com) says which plans are on sale.

- URL: `https://mcp.esports-odds.com/mcp` (Streamable HTTP)
- Header: `X-API-Key: <your key>` (or `Authorization: Bearer <your key>`)

Without a key, the hosted server answers as a demo: the next few matches of CS2, LoL, Dota 2
and Valorant, pre-match odds ten minutes late, placeholder source names, no live odds or history.
Leave the header out to try it; an empty or wrong key gets `401`.

## Claude Code

```sh
claude mcp add --transport http esports-odds https://mcp.esports-odds.com/mcp \
  --header "X-API-Key: eo_..."
```

## Cursor (`~/.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "esports-odds": {
      "url": "https://mcp.esports-odds.com/mcp",
      "headers": { "X-API-Key": "eo_..." }
    }
  }
}
```

## VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "esports-odds": {
      "type": "http",
      "url": "https://mcp.esports-odds.com/mcp",
      "headers": { "X-API-Key": "eo_..." }
    }
  }
}
```

## Clients that only run local servers (Claude Desktop and others)

The `esports-odds-mcp` package runs a local stdio server that forwards every call to the
hosted one. It needs [uv](https://docs.astral.sh/uv/).

```json
{
  "mcpServers": {
    "esports-odds": {
      "command": "uvx",
      "args": ["esports-odds-mcp"],
      "env": { "ESPORTS_ODDS_API_KEY": "eo_..." }
    }
  }
}
```

## Tools

| Tool | What it returns |
|---|---|
| `list_games` | Games covered and their slugs |
| `list_bookmakers` | Books and prediction markets collected, with freshness |
| `find_matches` | Matches by game, team name and start time |
| `get_match_odds` | Current odds of a match on every source, best price per outcome |
| `get_odds_history` | Latest price changes of a market |
| `get_live_matches` | Matches in play with their live odds (Dev: 15 s late, Pro: real time) |

Try: "Which bookmaker has the best price on Vitality to win their next CS2 match?" or
"How did the sharp book's price on T1 move before their last LCK match?"
