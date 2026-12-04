# Reuse a tested lesson

The local notebook helps Codex carry a design or engineering lesson into the next game. Each entry names its source game, records an evidence path relative to that game and hashes the evidence. The notebook lives under the ignored `.forge/` directory in this checkout. It stores the short lesson and evidence reference. The actual playtest files stay in the game.

```sh
python3 scripts/lessons.py add --project games/my-game --topic "first-time controls" --lesson "Name the destination in the HUD after pickup." --evidence game-forge/playtests.md
python3 scripts/lessons.py find "controls"
```

Codex should consider whether a past observation applies to the new brief. Record the tested behavior and platform so each design decision has context.

# Prioritize post-launch work

Export two disjoint time windows of your own aggregate counts. Use columns `date,metric,successes,eligible` with one row per metric per date. Define the denominator and observation window consistently. For example, only include cohorts old enough to observe day-seven retention.

```sh
python3 scripts/liveops.py --baseline before.csv --current after.csv --lower-is-better crash_rate --out investigation.json
```

The report includes counts, pooled rates, percentage-point changes and suggested checks. Adverse changes are sorted by size. Missing cohorts stay marked. An investigation describes a hypothesis; check player mix, sample size and instrumentation before attributing a change to a release. An owner can ask Codex to implement a proposed experiment in a local staging copy and rerun the relevant playtests. Use `market.py` for public metrics. These helpers run when invoked.
