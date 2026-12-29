"""Stream live esports odds over WebSocket with the esports-odds API.

Connects to wss://api.esports-odds.com/v1/live/ws, subscribes to one or more games (or
specific match ids, or every live match), prints the initial snapshot and each live price
change, monitors the 30-second server heartbeat, and exits cleanly on 4403 when the key's
plan does not include live WebSocket access (Pro and free beta keys). After a dropped
connection it resumes from the last message it applied (`seq`), or takes a fresh snapshot
when the server cannot replay the gap.

    ESODDS_KEY=eo_... python live_ws.py cs2 valorant
    ESODDS_KEY=eo_... python live_ws.py --match 48377
    ESODDS_KEY=eo_... python live_ws.py --auth-message cs2

Python 3.10+, requires websockets 14+ (`pip install "websockets>=14"`).
Betting may be restricted where you live: check the law and each bookmaker's terms.
Docs: https://esports-odds.com/docs#websocket
"""

import asyncio
import json
import os
import sys

import websockets
from websockets.exceptions import ConnectionClosed

WS_URL = os.environ.get("ESODDS_WS_URL", "wss://api.esports-odds.com/v1/live/ws")
KEY = os.environ.get("ESODDS_KEY", "")
HEARTBEAT_TIMEOUT = 75.0  # server sends a heartbeat every 30 s; ping after two missed slots
PING_TIMEOUT = 10.0
REGROUP_DELAY = 0.5  # several merges signalled together cost one subscribe
FATAL_CODES = {4400, 4401, 4403}


class StreamError(Exception):
    """Application error sent by the server right before closing the WebSocket."""

    def __init__(self, code: int, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def parse_args(argv: list[str]) -> tuple[list[str], list[int], bool]:
    """Return `(games, match_ids, auth_message)` from CLI arguments."""
    games: list[str] = []
    matches: list[int] = []
    auth_message = False
    it = iter(argv)
    for arg in it:
        if arg == "--auth-message":
            auth_message = True
        elif arg == "--match":
            try:
                matches.append(int(next(it)))
            except (StopIteration, ValueError) as e:
                raise SystemExit("Usage: --match MATCH_ID (integer)") from e
        elif arg.startswith("-"):
            raise SystemExit(
                "Usage: ESODDS_KEY=eo_... python live_ws.py [--auth-message] "
                "[--match ID ...] [GAME ...]"
            )
        else:
            games.append(arg)
    return games, matches, auth_message


class Cursor:
    """Where this client is in the stream. The working state passed to `apply_message` and
    this cursor always move together and nothing is evicted locally, even past the server's
    ceiling: a compacted replay can hold more matches than the server serves while it is
    applied. So the output of match data is locked (`locked`) from the start of a replay, or
    from a disconnection, until a `resumed` has been fully applied (`count` messages, zero
    included) or a `snapshot` has replaced everything and dropped the held lines. Control
    messages (heartbeat, pong, resync) never release them.

    It holds the server process (`epoch`), the subscription (`filter`) and the `seq` of the
    last message APPLIED. Only applied messages move it: the `head` of a `resumed`, the
    `head` of a `resync` and any heartbeat received while locked are not cursors, so a cut
    anywhere in a replay resumes from the last message that really arrived."""

    def __init__(self):
        self.epoch: str | None = None
        self.filter: str | None = None
        self.seq: int | None = None
        self.locked = False  # data output is held back
        self.pending: int | None = None  # messages of the current replay still to come
        self.held: list[str] = []  # data lines of an incomplete replay

    def disconnected(self) -> None:
        """The connection dropped: lock the output of data until the next resumed is fully
        applied or a snapshot replaces everything. The working state, `seq` and held lines
        stay as they are."""
        self.locked, self.pending = True, None

    def payload(self) -> dict | None:
        if self.epoch is None or self.filter is None or self.seq is None:
            return None
        return {"epoch": self.epoch, "seq": self.seq, "filter": self.filter}


def subscribe_message(games: list[str] | tuple[str, ...] = (),
                      matches: list[int] | tuple[int, ...] = (),
                      cursor: Cursor | None = None) -> dict:
    """Build a `subscribe` payload; omitting both filters subscribes to every live match.
    With a `cursor` that has seen a snapshot, ask to resume (same filters as before)."""
    msg: dict = {"op": "subscribe"}
    if games:
        msg["games"] = list(games)
    if matches:
        msg["matches"] = list(matches)
    if cursor is not None and cursor.payload():
        msg["resume"] = cursor.payload()
    return msg


def format_match(match: dict) -> list[str]:
    """Human-readable lines for one `LiveMatch` object (same schema as GET /v1/live)."""
    comp = f" · {match['competition']}" if match.get("competition") else ""
    header = (f"[{match['game']}] #{match['match_id']}  "
              f"{match['team1']['name']} vs {match['team2']['name']}{comp}")
    lines = [header]
    for market in match.get("markets", ()):
        line_str = "" if market.get("line") is None else f" {market['line']:+g}"
        best = market.get("best") or {}
        if best:
            prices = "  ".join(
                f"{outcome} {info['price']:.2f} ({info['bookmaker']})"
                for outcome, info in sorted(best.items())
            )
        else:
            prices = "all prices suspended"
        lines.append(f"    {market['market_type']} {market['period']}{line_str}: {prices}")
    return lines


def apply_message(state: dict[int, dict], msg: dict, cursor: Cursor | None = None) -> list[str]:
    """Like `_apply`, but with a cursor the data lines of a replay are held until all the
    `count` messages of its `resumed` (zero included) are applied; a lock set by a
    disconnection is lifted only by that, or by a snapshot, which also drops the held lines.
    Control messages print their own line and never release held data."""
    lines = _apply(state, msg, cursor)
    if cursor is None:
        return lines
    kind = msg.get("type")
    if kind == "snapshot":
        cursor.locked, cursor.pending, cursor.held = False, None, []
        return lines
    if kind == "resumed":
        count = int(msg.get("count") or 0)
        if count:
            cursor.locked, cursor.pending = True, count
            return lines
        cursor.locked, cursor.pending = False, None
        out, cursor.held = lines + cursor.held, []
        return out
    if kind in ("match", "removed") and cursor.locked:
        cursor.held += lines
        if cursor.pending is not None:
            cursor.pending -= 1  # counted even when `seq` says it was already applied
            if cursor.pending <= 0:
                cursor.locked, cursor.pending = False, None
                out, cursor.held = cursor.held, []
                return out
        return []
    return lines


def _apply(state: dict[int, dict], msg: dict, cursor: Cursor | None = None) -> list[str]:
    """Update `state` (`match_id -> LiveMatch`) from one server frame and return log lines.
    With a `cursor`: a snapshot always replaces the state and the cursor (its `seq` may be
    equal after a filter change, or lower after a restart); `match` / `removed` already
    applied (`seq` not above the cursor) are skipped; a heartbeat with `seq` moves the
    cursor once a snapshot or a resume gave it a context."""
    kind = msg.get("type")
    seq = msg.get("seq")
    if kind in ("match", "removed") and cursor is not None and cursor.seq is not None \
            and isinstance(seq, int) and seq <= cursor.seq:
        return []
    if kind == "snapshot":
        state.clear()
        if cursor is not None:
            cursor.epoch, cursor.filter, cursor.seq = msg.get("epoch"), msg.get("filter"), seq
        lines = [f"snapshot: {len(msg['matches'])} live match(es)"]
        for match in msg["matches"]:
            state[match["match_id"]] = match
            lines.extend(format_match(match))
        return lines
    if kind == "resumed":
        if cursor is not None:
            cursor.epoch, cursor.filter = msg.get("epoch"), msg.get("filter")
        return [f"resumed after #{msg.get('from')}: {msg.get('count', 0)} change(s) replayed"]
    if kind == "resync":
        return [f"resync ({msg.get('reason')}): the gap cannot be replayed, snapshot follows"]
    if kind == "match":
        match = msg["match"]
        state[match["match_id"]] = match
        if cursor is not None and isinstance(seq, int):
            cursor.seq = seq
        return format_match(match)
    if kind == "removed":
        mid = msg["match_id"]
        gone = state.pop(mid, None)
        if cursor is not None and isinstance(seq, int):
            cursor.seq = seq
        label = f" ({gone['team1']['name']} vs {gone['team2']['name']})" if gone else ""
        why = f" [{msg['reason']}]" if msg.get("reason") else ""
        if msg.get("replaced_by"):  # merged into that match, which has its own team order
            why += f" now #{msg['replaced_by']}"
        return [f"removed #{mid}{label}: no open live price{why}"]
    if kind == "heartbeat":
        if (cursor is not None and not cursor.locked and cursor.seq is not None
                and isinstance(seq, int)):  # not a cursor before a subscription or mid-replay
            cursor.seq = max(cursor.seq, seq)
        return []
    if kind == "pong":
        return []
    if kind == "error":
        raise StreamError(int(msg.get("code", 0)), str(msg.get("message", "stream error")))
    return []


def follow_merge(matches: list[int], msg: dict) -> bool:
    """A match followed by id (`--match`) was merged into another one: follow that one
    instead. True when `matches` changed and the subscription must be sent again (the
    server does not move a subscription by itself)."""
    if msg.get("type") != "removed" or not msg.get("replaced_by") or msg["match_id"] not in matches:
        return False
    old, new = msg["match_id"], msg["replaced_by"]
    matches[:] = [m for m in matches if m not in (old, new)] + [new]
    return True


def explain_close(code: int, reason: str = "") -> str:
    """Clear explanation for custom 44xx WebSocket close codes."""
    detail = f" ({reason})" if reason else ""
    if code == 4401:
        return f"Authentication failed (4401){detail}: check ESODDS_KEY."
    if code == 4403:
        return (f"Access denied (4403){detail}: the live WebSocket requires a real-time "
                "Pro or free beta key (Free keys are delayed, Dev has no WebSocket).")
    if code == 4429:
        return f"Rate or connection limit reached (4429){detail}."
    if code == 4408:
        return f"Client too slow (4408){detail}: reconnecting (resume or a fresh snapshot)."
    if code == 4400:
        return f"Invalid client message (4400){detail}."
    return f"WebSocket closed ({code}){detail}."


async def listen_once(
    ws,
    *,
    key: str,
    games: list[str] | tuple[str, ...] = (),
    matches: list[int] | tuple[int, ...] = (),
    auth_message: bool = False,
    state: dict[int, dict] | None = None,
    cursor: Cursor | None = None,
    on_line=print,
    heartbeat_timeout: float = HEARTBEAT_TIMEOUT,
) -> dict[int, dict]:
    """Authenticate (if `auth_message`), subscribe, and process frames on an open socket.
    A list passed as `matches` is updated when a followed match is merged."""
    live = state if state is not None else {}
    matches = matches if isinstance(matches, list) else list(matches)
    if auth_message:
        # Browsers cannot set X-API-Key on a WebSocket; send auth within 5 seconds instead.
        await ws.send(json.dumps({"op": "auth", "key": key}))
    await ws.send(json.dumps(subscribe_message(games, matches, cursor)))
    clock = asyncio.get_running_loop().time
    resubscribe_at = None  # set by a merge of a followed match
    while True:
        if resubscribe_at is not None and clock() >= resubscribe_at:
            await ws.send(json.dumps(subscribe_message(games, matches)))  # one request
            resubscribe_at = None
        wait = heartbeat_timeout if resubscribe_at is None else max(0.0, resubscribe_at - clock())
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=wait)
        except (TimeoutError, asyncio.TimeoutError):  # noqa: UP041  (distinct before 3.11)
            if resubscribe_at is not None:
                continue
            await ws.send(json.dumps({"op": "ping"}))
            raw = await asyncio.wait_for(ws.recv(), timeout=PING_TIMEOUT)
        msg = json.loads(raw)
        for line in apply_message(live, msg, cursor):
            on_line(line)
        if follow_merge(matches, msg) and resubscribe_at is None:
            resubscribe_at = clock() + REGROUP_DELAY


async def stream(
    games: list[str] | tuple[str, ...] = (),
    matches: list[int] | tuple[int, ...] = (),
    *,
    key: str = KEY,
    url: str = WS_URL,
    auth_message: bool = False,
) -> None:
    """Connect and stream live odds, reconnecting with backoff on transient drops."""
    headers = {} if auth_message else {"X-API-Key": key}
    state: dict[int, dict] = {}
    matches = list(matches)  # kept across reconnections, merges included
    cursor = Cursor()  # kept across reconnections: the next connection resumes from it
    delay = 1.0
    while True:
        try:
            async with websockets.connect(
                url,
                additional_headers=headers,
                user_agent_header="esports-odds-examples",
                ping_interval=None,  # application-level 30 s heartbeat + {"op": "ping"}
            ) as ws:
                delay = 1.0
                await listen_once(
                    ws, key=key, games=games, matches=matches,
                    auth_message=auth_message, state=state, cursor=cursor,
                )
        except StreamError as e:
            if e.code in FATAL_CODES:
                raise SystemExit(explain_close(e.code, e.message)) from e
            if e.code == 4429:
                delay = max(delay, 15.0)
            print(explain_close(e.code, e.message), file=sys.stderr)
        except ConnectionClosed as e:
            code = e.rcvd.code if e.rcvd else 1006
            reason = e.rcvd.reason if e.rcvd else ""
            if code in FATAL_CODES:
                raise SystemExit(explain_close(code, reason)) from e
            if code == 1000:
                return
            if code == 4429:
                delay = max(delay, 15.0)
            print(explain_close(code, reason), file=sys.stderr)
        except (TimeoutError, asyncio.TimeoutError, OSError) as e:  # noqa: UP041
            print(f"Connection lost ({e}), reconnecting in {delay:.0f}s...", file=sys.stderr)
        cursor.disconnected()
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60.0)


def main() -> None:
    if not KEY:
        sys.exit("Set ESODDS_KEY to your API key.")
    games, matches, auth_message = parse_args(sys.argv[1:])
    try:
        asyncio.run(stream(games, matches, auth_message=auth_message))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
