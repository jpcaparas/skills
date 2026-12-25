#!/usr/bin/env python3
"""Group resolved package instances by the direct declarations keeping them reachable."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import TypedDict


class Group(TypedDict):
    roots: list[str]
    instances: list[str]


class Report(TypedDict):
    groups: list[Group]
    unreachable: list[str]


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result or not key.strip():
            raise ValueError(f"use unique, non-blank labels and instance IDs; got {key!r}")
        result[key] = value
    return result


def load_graph(path: Path) -> tuple[dict[str, str], dict[str, list[str]]]:
    data: object = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or data.keys() != {"roots", "edges"}:
        raise ValueError('supply a resolved graph with exactly two objects: "roots" and "edges"')
    roots, edges = data["roots"], data["edges"]
    if not isinstance(roots, dict) or not roots or not isinstance(edges, dict):
        raise ValueError('provide at least one declaration in "roots" and an "edges" object')

    def check_target(source: str, target: object) -> None:
        if not isinstance(target, str) or target not in edges:
            raise ValueError(f"{source!r} refers to {target!r}; define its edges (use [] for a leaf)")

    for label, instance in roots.items():
        check_target(label, instance)
    for instance, children in edges.items():
        if not isinstance(children, list):
            raise ValueError(f"list the dependencies of {instance!r} as an array of instance IDs")
        for child in children:
            check_target(instance, child)
    return roots, edges


def root_owners(roots: dict[str, str], edges: dict[str, list[str]]) -> Report:
    owners: dict[str, list[str]] = defaultdict(list)
    for label, start in sorted(roots.items()):
        pending = [start]
        seen: set[str] = set()
        while pending:
            node = pending.pop()
            if node in seen:
                continue
            seen.add(node)
            owners[node].append(label)
            pending.extend(edges[node])

    groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for instance in sorted(owners):
        groups[tuple(owners[instance])].append(instance)
    return {
        "groups": [
            {"roots": list(labels), "instances": instances}
            for labels, instances in sorted(groups.items())
        ],
        "unreachable": sorted(edges.keys() - owners.keys()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="A group disappears only if all its roots go and the remaining edges stay fixed.",
    )
    parser.add_argument(
        "graph", type=Path, help='resolved JSON, e.g. {"roots":{"app:a":"a@1"},"edges":{"a@1":[]}}'
    )
    args = parser.parse_args()
    try:
        roots, edges = load_graph(args.graph)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(root_owners(roots, edges), indent=2))


if __name__ == "__main__":
    main()
