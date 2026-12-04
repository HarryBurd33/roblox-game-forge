"""Compare two creator-supplied cohort exports and prioritize local investigations."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .production import cohort_report
else:
    from production import cohort_report


def compare(before_path, after_path, adverse):
    before = cohort_report(before_path)
    after = cohort_report(after_path)
    baselines = {m["metric"]: m for m in before["metrics"]}
    current = {m["metric"]: m for m in after["metrics"]}
    rows = []
    for name in sorted(set(baselines) | set(current)):
        left, right = baselines.get(name), current.get(name)
        row = {"metric": name, "baseline": left, "current": right, "delta_pp": None,
               "status": "missing observations", "next_check": "Collect comparable disjoint cohorts."}
        if left and right:
            if left["last_date"] >= right["first_date"]:
                raise ValueError(f"{name}: baseline and current date windows must be ordered and disjoint.")
            if left["eligible"] and right["eligible"]:
                delta = 100 * (right["successes"] / right["eligible"] - left["successes"] / left["eligible"])
                row["delta_pp"] = round(delta, 2)
                worse = delta > 0 if name in adverse else delta < 0
                row["status"] = "investigate" if worse else "monitor"
                row["next_check"] = (right["suggested_investigation"] or
                                     "Inspect the relevant flow and acquisition mix, then test one change.")
        rows.append(row)
    rows.sort(key=lambda r: (r["status"] != "investigate", -abs(r["delta_pp"] or 0), r["metric"]))
    return {"basis": "Owner-supplied disjoint cohort counts. Rates and priority are descriptive.",
            "lower_is_better": sorted(adverse), "metrics": rows}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--current", type=Path, required=True)
    p.add_argument("--lower-is-better", metavar="METRIC", action="append", default=[],
                   help="Treat an increased rate as adverse, e.g. crash_rate. All other rates are higher-is-better.")
    p.add_argument("--out", type=Path, help="Write JSON to a new local file; defaults to stdout")
    args = p.parse_args(argv)
    try:
        data = compare(args.baseline, args.current, set(args.lower_is_better))
        text = json.dumps(data, ensure_ascii=False, indent=2)
        if args.out:
            if __package__:
                from .places import new_file
            else:
                from places import new_file
            if not new_file(args.out, (text+"\n").encode("utf-8")):
                raise ValueError("Choose a new output path.")
        else:
            print(text)
        return 0
    except (ValueError, OSError) as exc:
        print(f"Liveops: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
