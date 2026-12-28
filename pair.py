"""Pair synthetic or permitted wing test runs at comparable conditions."""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import sys

CONDITIONS = ("speed_mm_s", "yaw_mdeg", "ride_um")


@dataclass
class Edge:
    to: int
    reverse: int
    cost: Fraction
    available: bool = True


def connect(graph, start, end, cost=Fraction(0)):
    edge = Edge(end, len(graph[end]), cost)
    graph[end].append(Edge(start, len(graph[start]), -cost, False))
    graph[start].append(edge)
    return edge


def augment(graph, source, sink):
    """Find the cheapest way to add one pair, allowing earlier pairs to be reassigned."""
    distance = [None] * len(graph)
    parent = [None] * len(graph)
    distance[source] = Fraction(0)
    for _ in range(len(graph) - 1):
        updated = False
        for start, edges in enumerate(graph):
            if distance[start] is None:
                continue
            for edge in edges:
                if not edge.available:
                    continue
                candidate = distance[start] + edge.cost
                if distance[edge.to] is None or candidate < distance[edge.to]:
                    distance[edge.to] = candidate
                    parent[edge.to] = (start, edge)
                    updated = True
        if not updated:
            break
    if parent[sink] is None:
        return False
    node = sink
    while node != source:
        previous, edge = parent[node]
        edge.available = False
        graph[node][edge.reverse].available = True
        node = previous
    return True


def integer(record, field, low):
    value = record[field]
    if type(value) is not int or not low <= value <= 10**9:
        raise ValueError(f"{field} must be a whole number in [{low}, 10^9]")
    return value


def runs(model, key):
    rows = model[key]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 40:
        raise ValueError(f"{key} must contain 1 to 40 runs")
    seen = set()
    for row in rows:
        name = row["id"]
        if not isinstance(name, str) or not name.strip() or len(name) > 100 or name in seen:
            raise ValueError(f"{key}: invalid or duplicate run ID")
        seen.add(name)
        for field in ("speed_mm_s", "ride_um"):
            integer(row, field, 1)
        for field in ("yaw_mdeg", "downforce_mn"):
            integer(row, field, -10**9)
    return sorted(rows, key=lambda row: row["id"])


def pair(model):
    baseline, candidate = runs(model, "baseline"), runs(model, "candidate")
    limits = [integer(model["tolerances"], field, 1) for field in CONDITIONS]
    start, offset = 0, len(baseline) + 1
    end = offset + len(candidate)
    graph = [[] for _ in range(end + 1)]
    for i in range(len(baseline)):
        connect(graph, start, i + 1)
    for j in range(len(candidate)):
        connect(graph, offset + j, end)
    comparisons = []
    for i, first in enumerate(baseline):
        for j, second in enumerate(candidate):
            deltas = [second[field] - first[field] for field in CONDITIONS]
            if any(abs(delta) > limit for delta, limit in zip(deltas, limits)):
                continue
            cost = sum(Fraction(abs(delta), limit) for delta, limit in zip(deltas, limits))
            row = {
                "baseline": first["id"],
                "candidate": second["id"],
                "conditions_delta": dict(zip(CONDITIONS, deltas)),
                "downforce_delta_mn": second["downforce_mn"] - first["downforce_mn"],
            }
            comparisons.append((row, connect(graph, i + 1, offset + j, cost)))

    while augment(graph, start, end):
        pass

    matches = [row for row, edge in comparisons if not edge.available]
    used = {side: {row[side] for row in matches} for side in ("baseline", "candidate")}
    eligible = {side: {row[side] for row, _ in comparisons} for side in ("baseline", "candidate")}
    unmatched = {
        side: [{
            "id": row["id"],
            "reason": "competing_match" if row["id"] in eligible[side] else "outside_tolerance",
        } for row in rows if row["id"] not in used[side]]
        for side, rows in (("baseline", baseline), ("candidate", candidate))
    }
    return {"pairs": matches, "unmatched": unmatched}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    args = parser.parse_args()
    try:
        result = pair(json.loads(args.runs.read_text(encoding="utf-8")))
    except (OSError, TypeError, ValueError, KeyError) as error:
        print(f"Invalid wing test input: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["pairs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
