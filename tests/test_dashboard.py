import hashlib
import itertools
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from analysis import ROOT, YEARS


class DashboardBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run([sys.executable, str(ROOT / 'analysis.py'), '--out', directory], check=True)
            artifact = Path(directory) / 'dashboard.html'
            cls.html = artifact.read_text(encoding='utf-8') if artifact.exists() else ''

    def payload(self):
        match = re.search(r'<script id="snapshot" type="application/json">(.*?)</script>', self.html, re.S)
        if match is None:
            self.fail('Built dashboard must embed its reproducible data payload')
        return json.loads(match[1])

    def test_dashboard_covers_all_ten_distinct_ordered_year_pairs(self):
        data = self.payload()
        self.assertEqual(data['years'], list(YEARS))
        actual = {(p['start_year'], p['end_year']) for p in data['comparisons']}
        self.assertEqual(actual, set(itertools.combinations(YEARS, 2)))
        self.assertEqual(len(data['comparisons']), len(actual))

    def test_dashboard_checkpoints_match_published_counts_and_rates(self):
        data = self.payload()
        baseline = next(p for p in data['comparisons'] if (p['start_year'], p['end_year']) == (2022, 2025))
        self.assertEqual(baseline['national']['change_k'], -4089)
        self.assertEqual(baseline['national']['rate_change_tenths'], -25)
        self.assertEqual(len(baseline['sectors']), 11)
        self.assertEqual(baseline['residual_change_k'], 0)
        recent = next(p for p in data['comparisons'] if p['start_year'] == 2024)
        self.assertEqual(recent['residual_change_k'], 2)
        self.assertEqual(data['series']['Private education and health services'][-1][1], 54)

    def test_embedded_data_names_the_snapshot_used_to_build_it(self):
        snapshot = (ROOT / 'data/jolts_annual.csv').read_bytes()
        self.assertEqual(self.payload()['source_snapshot_sha256'], hashlib.sha256(snapshot).hexdigest())

    def test_dashboard_uses_no_external_runtime_assets(self):
        self.assertIn('<title>U.S. Job Openings Explorer</title>', self.html)
        self.assertNotRegex(self.html, r'<script\b[^>]*\bsrc=|<link\b[^>]*\brel="stylesheet"')
