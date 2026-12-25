"""Offline checks of the paired Choice report."""

import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

from replay_choices import compare


SCRIPTS = Path(__file__).resolve().parent
HEADER = 'id,label,before,before_p,after,after_p\n'


class ReplayTests(unittest.TestCase):
    def test_an_extra_correct_pick_hides_a_new_automatic_error(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / 'replay_choices.py'),
             str(SCRIPTS.parent / 'evals/files/routes.csv'),
             '--before', '0.90', '--after', '0.90'],
            check=True, capture_output=True, text=True,
        )
        self.assertEqual(json.loads(result.stdout), {
            'rows': 10, 'paired_picks': 9, 'changed_picks': 3,
            'corrected': 2, 'regressed': 1, 'changed_actions': 6,
            'before': {'correct_picks': 8, 'automatic': 7, 'automatic_errors': 0,
                       'review': 3, 'failures': 0},
            'after': {'correct_picks': 8, 'automatic': 8, 'automatic_errors': 1,
                      'review': 2, 'failures': 1},
        })

    def test_gate_changes_are_not_label_flips(self) -> None:
        rows = HEADER + 'a,x,x,0.9,x,0.9\nb,y,x,0.7,z,0.6\nc,y,-,-,-,-\n'
        result = compare(csv.reader(io.StringIO(rows)), 0.9, 0.91)
        self.assertEqual(result.changed_actions, 1)
        self.assertEqual(result.changed_picks, 1)
        self.assertEqual(result.corrected + result.regressed, 0)
        self.assertEqual(result.before.automatic, 1)
        self.assertEqual(result.after.review, 3)
        self.assertEqual(result.after.failures, 1)

    def test_invalid_or_incomplete_evidence_cannot_generate_a_report(self) -> None:
        valid = 'a,x,x,0.9,x,0.9\n'
        for data in ('', HEADER, valid, HEADER + valid * 2, HEADER + 'a,,x,1,y,0',
                     HEADER + 'a,x,x,1,y', HEADER + 'a,x,x,1,-,1',
                     HEADER + 'a,x,x,nan,y,0', HEADER + 'a,x,x,1,y,1.01'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                compare(csv.reader(io.StringIO(data)), 0.9, 0.9)

    def test_invalid_threshold_fails_before_reporting(self) -> None:
        for threshold in (-0.01, float('nan'), 1.1):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                compare(csv.reader([HEADER, 'a,x,x,1,y,0']), threshold, 0.9)
