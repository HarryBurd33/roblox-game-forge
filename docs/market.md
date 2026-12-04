# Local Roblox market research

Use public Roblox listings, Charts and firsthand play to choose a small set of comparable experiences. Record each game's universe ID, the chart or search surface, the date and sort, the listing promise, what you observed in play and the design question it raises. Use the universe ID for sampling. A game listing URL normally identifies a place. [Roblox Charts](https://www.roblox.com/charts) · [Roblox Discovery](https://create.roblox.com/docs/discovery) · [Roblox games API](https://create.roblox.com/docs/cloud/reference/domains/games)

## Build a local watchlist history

Run these examples from the tooling checkout. Replace the example universe IDs with your comparisons. On Windows, use `py -3` in place of `python3`.

```sh
python3 scripts/market.py record --db .forge/market.sqlite3 383310974 994732206
python3 scripts/market.py history --db .forge/market.sqlite3 383310974 994732206
```

Run `record` again at the times you want to compare. Each invocation requests one snapshot per distinct ID and records the public response with its UTC observation time and source URL. A failed request has a UTC failure time and an error, and an incomplete response retains the counts that were available. If any attempt failed or was incomplete, the command prints all results and exits with status `1`. You can retry only the affected IDs. A retry records a new attempt with its own time. All attempts from an invocation commit together after collection. If collection is interrupted before the commit, rerun for new observations.

Omit IDs from `history` to see every recorded universe. Each game shows its attempted observations, including errors and missing fields. The report lists requested IDs with no local attempts separately. Each metric compares successive available values for that game, gives both UTC timestamps and the elapsed seconds, and counts omitted attempts. The first observation begins the local history. A comparison needs two distinct observation times.

`concurrent_players` is the public count at the sampled moment. `total_visits` is the cumulative counter. Its delta is the end count minus the start count, with decreases flagged for inspection. Compare games across similar times and interval lengths. These samples leave private retention, revenue, and unsampled peaks unknown. The report and database stay local. Roblox receives public requests for the selected IDs.

## Compare original pitches

Save at least two original pitches in a local JSON file and run `python3 scripts/market.py pitches --json pitches.json`. The command reads your design judgments and adds three equally weighted ratings, each from 0 to 4. It prints the anchors, rationale, evidence references, uncertainties and proposed next test. Equal totals tie. Ratings rank candidates for prototype testing. Commercial outcomes remain unknown.

Use the anchors printed in `rubric_scale_0_to_4`, in ascending order, to assign each rating. Evidence ranges from no observations to direct evidence across repeat tests. Feasibility ranges from blocked core work to an implemented and tested core loop. Clarity ranges from no player goal to first-time players demonstrating the intended understanding. Support any positive evidence rating with a reference such as a dated playtest, a local watchlist comparison, or a dated observation from [Roblox Charts](https://www.roblox.com/charts). The command preserves the references you supply and leaves their review to the person scoring the pitch.

```json
[
  {
    "name": "Canopy Dispatch",
    "pitch": "Deliver seeds by glider and change the routes by growing new canopy landings.",
    "evidence": {"rating": 0, "reason": "The audience and replay loop are design hypotheses."},
    "feasibility": {"rating": 2, "reason": "A prototype needs one glider route and two landing pads."},
    "clarity": {"rating": 2, "reason": "Cozy explorers choose a seed and make one delivery per flight."},
    "uncertainty": "Players may miss the link between deliveries and changed routes.",
    "next_test": "Watch a player choose a return route after making their first delivery."
  },
  {
    "name": "Brookkeepers",
    "pitch": "Cooperate to float lanterns through channels shaped by player-placed rocks.",
    "evidence": {"rating": 0, "reason": "The cooperative play is a design hypothesis."},
    "feasibility": {"rating": 1, "reason": "Reliable multiplayer water motion is still an open dependency."},
    "clarity": {"rating": 2, "reason": "Players guide a lantern downstream by moving obstacles."},
    "uncertainty": "Players may enjoy arranging the rocks without completing a run.",
    "next_test": "Observe two players completing one short channel with simulated water motion."
  }
]
```
