"""Check both outputs and prove a minimum using the 277 disclosed values only."""
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"), parse_float=Fraction)


def verify(policy, records, expected):
    """Use rational arithmetic on the decimal numbers in the certificate."""
    rows = policy["rows"]
    k, threshold = policy["k"], policy["threshold"]
    require(0 < k < len(rows) and threshold > 0, "Invalid policy")
    require(len({r["id"] for r in rows}) == len(rows), "Repeated reply ID")
    observed = [{} for _ in rows]
    for i, j, value in records:
        require(0 <= i < len(rows) and 0 <= j < len(rows[i]["caps"]), "Invalid index")
        require(j not in observed[i], "Repeated check")
        require(0 <= value <= rows[i]["caps"][j], "Score out of bounds")
        observed[i][j] = value

    def key(i, penalty):
        return rows[i]["base"] - penalty, -i

    best, worst = [], []
    for i, row in enumerate(rows):
        caps = row["caps"]
        require(len(caps) == len(row["lines"]) == len(set(row["lines"])), "Line mismatch")
        require(all(x >= 0 for x in caps), "Negative cap")
        best.append(key(i, max(observed[i].values(), default=0)))
        penalties = (observed[i].get(j, u) for j, u in enumerate(caps))
        worst.append(key(i, max(penalties, default=0)))

    order = sorted(range(len(rows)), key=best.__getitem__, reverse=True)
    selected, rejected = order[:k], order[k:]
    require(min(worst[i] for i in selected) > max(best[i] for i in rejected),
            "Membership remains unresolved")
    needed = {(i, j) for i in selected for j, u in enumerate(rows[i]["caps"])
              if u >= threshold}
    require(all(j in observed[i] for i, j in needed), "Citation remains unresolved")
    actual = [
        {"id": rows[i]["id"],
         "lines": sorted(rows[i]["lines"][j] for j, t in observed[i].items()
                         if t >= threshold)}
        for i in sorted(selected)
    ]
    require(actual == expected, "Selected replies or citations changed")

    # A rejected reply that can beat the weakest selected reply even when
    # the latter has its best compatible key needs a separate exclusion check.
    boundary = min(best[i] for i in selected)
    rivals = {i for i in rejected if key(i, 0) > boundary}
    minimum = len(needed) + len(rivals)
    require(minimum == len(records), "This lower bound did not establish minimality")
    groups = {i for i, _ in needed} | rivals
    require(groups == {i for i, j, t in records}, "Grouped bound was not attained")
    return dict(selected=k, mandatory=len(needed), rivals=len(rivals), minimum=minimum,
                grouped=len(groups), unseen=sum(len(r["caps"]) for r in rows) - minimum)


def run():
    return verify(read("policy.json"), read("log.json"), read("selected.json"))


if __name__ == "__main__":
    print(run())
