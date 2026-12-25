"""Compare two pinned Choice runs offline. Gate on winner probability >= threshold."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
import csv
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path


HEADER = ['id', 'label', 'before', 'before_p', 'after', 'after_p']


@dataclass
class Outcomes:
    correct_picks: int = 0
    automatic: int = 0
    automatic_errors: int = 0
    review: int = 0
    failures: int = 0

    def record(self, label: str, pick: str, raw: str, gate: float) -> str | None:
        if (pick, raw) == ('-', '-'):
            self.failures += 1
            self.review += 1
            return None
        probability = float(raw)
        if pick == '-' or not 0 <= probability <= 1:
            raise ValueError('invalid prediction')
        self.correct_picks += pick == label
        if probability < gate:
            self.review += 1
            return None
        self.automatic += 1
        self.automatic_errors += pick != label
        return pick


@dataclass
class Comparison:
    rows: int = 0
    paired_picks: int = 0
    changed_picks: int = 0
    corrected: int = 0
    regressed: int = 0
    changed_actions: int = 0
    before: Outcomes = field(default_factory=Outcomes)
    after: Outcomes = field(default_factory=Outcomes)


def compare(rows: Iterator[list[str]], before: float, after: float) -> Comparison:
    if not (0 <= before <= 1 and 0 <= after <= 1):
        raise ValueError('thresholds must be probabilities from 0 to 1')
    if next(rows, None) != HEADER:
        raise ValueError('expected CSV header: ' + ','.join(HEADER))
    result = Comparison()
    seen: set[str] = set()
    for number, row in enumerate(rows, 2):
        if len(row) != len(HEADER) or any(not s or s != s.strip() for s in row):
            raise ValueError(f'row {number}: supply six nonempty fields without padding')
        key, label, old, old_p, new, new_p = row
        if key in seen or label == '-':
            raise ValueError(f'row {number}: provide a unique id and independent label')
        seen.add(key)
        try:
            previous = result.before.record(label, old, old_p, before)
            proposed = result.after.record(label, new, new_p, after)
        except ValueError:
            raise ValueError(f'row {number}: use a pick and probability in [0,1] or -,- for failure') from None
        result.rows += 1
        result.changed_actions += previous != proposed
        if old != '-' and new != '-':
            result.paired_picks += 1
            result.changed_picks += old != new
            result.corrected += old != label and new == label
            result.regressed += old == label and new != label
    if not result.rows:
        raise ValueError('provide at least one labelled row')
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path, help='Columns: ' + ','.join(HEADER) + '. Use -,- for a failed prediction.')
    parser.add_argument('--before', type=float, required=True, help='baseline threshold')
    parser.add_argument('--after', type=float, required=True, help='candidate threshold')
    args = parser.parse_args()
    try:
        with args.csv.open(encoding='utf-8', newline='') as source:
            report = compare(csv.reader(source, strict=True), args.before, args.after)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(asdict(report), indent=2))


if __name__ == '__main__':
    main()
