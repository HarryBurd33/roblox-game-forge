# Discover experiences on Roblox Charts

List the current public chart sections, then look up one chart. These commands use anonymous requests to the Roblox-owned Charts backend. Python 3.9 or later is enough. On Windows, replace `python3` with `py -3`.

```sh
python3 scripts/charts.py list
python3 scripts/charts.py discover --chart top-playing-now --limit 15
python3 scripts/charts.py discover --chart top-trending --offset 15 --limit 15
```

The list command follows Roblox's section cursors and reports whether it reached the last page. Use an exact chart ID from that list, such as `top-trending`, `up-and-coming`, or `trending-in-adventure`. The discover command reads the experience array Roblox returns for one chart and prints JSON with the chart name, Roblox source URL, UTC fetch time, and the scope label when supplied. Each row includes the original position in Roblox's response, its universe ID, root place ID, listing URL, and player count when Roblox supplies it.

Entries stay in the source order. If a universe appears twice, the first occurrence keeps its rank. `--offset` and `--limit` slice the deduplicated rows from one response. A fresh call can change the ranks, so save one result when you need a consistent reference. The endpoint supplies a limited chart listing and can change as Roblox updates Charts. [Roblox Charts](https://www.roblox.com/charts) · [Roblox Discovery](https://create.roblox.com/docs/discovery#discover-top-charts-and-trending-sorts)

## Start a local watchlist

Pass `--watchlist-db` to take an independent public game snapshot for each returned universe. Keep this option to 20 selected rows or fewer. It records observations using the same database and schema as `market.py record`. The market samples have their own times and may differ from the chart's player count.

```sh
python3 scripts/charts.py discover --chart top-playing-now --limit 5 --watchlist-db .forge/market.sqlite3
python3 scripts/market.py history --db .forge/market.sqlite3
```

If a selected game snapshot fails, the chart and the recorded sampling outcomes still print, and the command exits with status `1`. [Local market research](market.md)

## Verified public source

On December 4, 2026, the listing command read five pages containing 26 experience charts. At 21:39:57 UTC, the Top Playing Now response had 97 unique entries. The first two were Adopt Me! (universe `383310974`) and Steal An Egg (universe `10563114921`). Both separate snapshots were written to a temporary watchlist and read back with `market.py history`. [Roblox Charts](https://www.roblox.com/charts)
