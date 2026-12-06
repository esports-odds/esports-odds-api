// Best price per outcome for upcoming esports matches, with the esports-odds API.
//
//   ESODDS_KEY=eo_... node best-prices.mjs valorant
//
// Node 18+ (built-in fetch), no dependencies. Docs: https://esports-odds.com/docs

const API = "https://api.esports-odds.com/v1";
const KEY = process.env.ESODDS_KEY;
const game = process.argv[2] ?? "cs2";

async function get(path, params = {}) {
  const url = `${API}${path}?${new URLSearchParams(params)}`;
  const res = await fetch(url, { headers: { "X-API-Key": KEY } });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}

if (!KEY) {
  console.error("Set ESODDS_KEY to your API key.");
  process.exit(1);
}

const matches = await get("/matches", { game, limit: 10 });
for (const m of matches) {
  const odds = await get(`/matches/${m.id}/odds`, { phase: "prematch" });
  const winner = odds.markets.find((k) => k.market_type === "winner" && k.period === "match");
  if (!winner) continue;
  const best = Object.entries(winner.best)
    .map(([outcome, b]) => `${outcome} ${b.price.toFixed(2)} (${b.bookmaker})`)
    .join("  ");
  console.log(`${m.scheduled_at.slice(0, 16)}  ${m.team1.name} vs ${m.team2.name}  ${best}`);
  await new Promise((r) => setTimeout(r, 2000)); // 30 requests a minute on the free plan
}
