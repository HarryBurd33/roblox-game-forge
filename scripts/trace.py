"""Compare observed gameplay states across two runs of the same input scenario."""
import argparse
import json
from pathlib import Path
import sys


CHANNELS = ("player", "server")


def read_trace(path):
    def unique(pairs):
        data = {}
        for key, value in pairs:
            if key in data:
                raise ValueError(f"Repeated JSON key: {key}")
            data[key] = value
        return data
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("A trace must be a JSON object.")
    for key in ("scenario", "revision", "run_id", "input_profile"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"Missing trace identifier: {key}")
    if not isinstance(data.get("steps"), list) or not data["steps"]:
        raise ValueError("No input steps were recorded.")
    ids = set()
    for step in data["steps"]:
        if not isinstance(step, dict):
            raise ValueError("Each step must be a JSON object.")
        for key in ("id", "input"):
            if not isinstance(step.get(key), str) or not step[key].strip():
                raise ValueError(f"A trace step needs a nonempty {key}.")
        if step["id"] in ids:
            raise ValueError(f"Duplicate step ID: {step['id']}")
        ids.add(step["id"])
        for channel in CHANNELS:
            fields = step.get(channel)
            if not isinstance(fields, dict) or not fields:
                raise ValueError(f"Unverified {channel} state at {step['id']}.")
            if any(not key.strip() or type(value) not in (bool, int, str)
                   or (isinstance(value, str) and not value.strip()) for key, value in fields.items()):
                raise ValueError("Use named boolean, integer or nonempty text invariants.")
    return data


def compare(baseline, candidate):
    for field in ("scenario", "input_profile"):
        if baseline[field] != candidate[field]:
            raise ValueError(f"The runs have different {field} values.")
    if baseline["run_id"] == candidate["run_id"]:
        raise ValueError("Supply two separately observed runs.")
    left, right = baseline["steps"], candidate["steps"]
    for idx, (before, after) in enumerate(zip(left, right), 1):
        for field in ("id", "input"):
            if before[field] != after[field]:
                return f"Step {idx}, {field}: {before[field]!r} became {after[field]!r}."
        for channel in CHANNELS:
            for key in sorted(before[channel].keys() | after[channel].keys()):
                if key not in before[channel] or key not in after[channel]:
                    return f"{before['id']}: {channel}.{key} was recorded in only one run."
                old, new = before[channel][key], after[channel][key]
                if type(old) != type(new) or old != new:
                    return f"{before['id']}: {channel}.{key} changed from {old!r} to {new!r}."
    if len(left) != len(right):
        return f"Input sequence length changed from {len(left)} to {len(right)} at step {min(len(left),len(right))+1}."
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args(argv)
    try:
        left, right = read_trace(args.baseline), read_trace(args.candidate)
        divergence = compare(left, right)
        if divergence:
            print(divergence)
            return 1
        print(f"{len(right['steps'])} observed checkpoints match for {right['scenario']} "
              f"({left['revision']} to {right['revision']}).")
        return 0
    except (OSError, ValueError, RecursionError) as error:
        print(f"Trace unavailable: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
