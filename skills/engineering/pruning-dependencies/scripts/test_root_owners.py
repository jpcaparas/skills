from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def analyse(graph: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "graph.json"
        path.write_text(graph, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("root_owners.py")), str(path)],
            capture_output=True,
            text=True,
            timeout=10,
        )


class RootOwnersTest(unittest.TestCase):
    def test_shared_cycle_survives_either_parent_but_not_both(self) -> None:
        result = analyse(json.dumps({
            "roots": {"web": "view", "cli": "print", "test": "palette@2"},
            "edges": {
                "view": ["palette@1", "theme"],
                "theme": ["palette@1"],
                "print": ["codec"],
                "codec": ["palette@1"],
                "palette@1": ["codec"],
                "palette@2": [],
                "obsolete": ["theme"],
            },
        }))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "groups": [
                {"roots": ["cli"], "instances": ["print"]},
                {"roots": ["cli", "web"], "instances": ["codec", "palette@1"]},
                {"roots": ["test"], "instances": ["palette@2"]},
                {"roots": ["web"], "instances": ["theme", "view"]},
            ],
            "unreachable": ["obsolete"],
        })

    def test_direct_declarations_can_also_be_transitive(self) -> None:
        result = analyse(json.dumps({
            "roots": {"app": "core", "worker": "core", "build": "tools"},
            "edges": {"core": [], "tools": ["core"]},
        }))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["groups"], [
            {"roots": ["app", "build", "worker"], "instances": ["core"]},
            {"roots": ["build"], "instances": ["tools"]},
        ])

    def test_rejects_ambiguous_or_incomplete_graphs_without_reporting_savings(self) -> None:
        for graph, diagnostic in [
            ('{"roots":{"a":"x","a":"y"},"edges":{"x":[],"y":[]}}', "unique"),
            ('{"roots":{"a":"x"},"edges":{"x":["y"],"x":[],"y":[]}}', "unique"),
            ('{"roots":{"a":"x"},"edges":{}}', "'x'"),
            ('{"roots":{"a":"x"},"edges":{"x":["missing"]}}', "missing"),
            ('{"roots":{"a":"x"},"edges":{"x":"y","y":[]}}', "array"),
            ('{"roots":{},"edges":{"x":[]}}', "declaration"),
        ]:
            with self.subTest(graph=graph):
                result = analyse(graph)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(diagnostic, result.stderr)
