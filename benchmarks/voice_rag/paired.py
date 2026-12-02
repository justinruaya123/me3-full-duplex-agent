"""Summarize paired outcomes, resampling whole synthetic document families."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random
import statistics


def summarize(before, after, metric):
    candidate = {row["id"]: row for row in after}
    if len(candidate) != len(before) or {row["id"] for row in before} != candidate.keys():
        raise ValueError("Unmatched turn IDs")
    groups = defaultdict(list)
    gained = lost = 0
    for row in before:
        difference = int(metric(candidate[row["id"]])) - int(metric(row))
        groups[row["id"].rsplit("-", 1)[0]].append(difference)
        gained += difference > 0
        lost += difference < 0
    pairs = len(before)
    family_means = [statistics.mean(group) for group in groups.values()]
    rng = random.Random(138)
    draws = sorted(100 * statistics.mean(rng.choices(family_means, k=len(groups)))
                   for _ in range(10000))
    return {"pairs":pairs, "families":len(groups), "gained":gained, "lost":lost,
            "difference_pp":round(100 * (gained - lost) / pairs, 3),
            "family_bootstrap_95_pp":[round(draws[249], 3), round(draws[9749], 3)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    old, new = (json.loads(path.read_text()) for path in (args.baseline, args.candidate))
    if old["manifest_sha256"] != new["manifest_sha256"] or old["assets"] != new["assets"]:
        raise ValueError("Mismatched fixture or encoder")
    metrics = {}
    for label, filter_case, score in [
        ("supported_answer", lambda r: r["gold_roles"] > 0, lambda r: r["supported_answer"]),
        ("correct_abstention", lambda r: not r["gold_roles"], lambda r: r["correct_abstention"]),
        ("comparison", lambda r: r["type"] == "comparison", lambda r: r["supported_answer"]),
        ("followup", lambda r: r["type"] == "followup", lambda r: r["supported_answer"]),
    ]:
        metrics[label] = summarize([r for r in old["rows"] if filter_case(r)],
                                   [r for r in new["rows"] if filter_case(r)], score)
    print(json.dumps({"baseline": old["commit"], "candidate": new["commit"], "metrics":metrics},
                     indent=2))


if __name__ == "__main__":
    main()
