import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from analysis import ROOT, load_snapshot


class PipelineTests(unittest.TestCase):
    def test_full_bridge_reconciles_and_finds_largest_decline(self):
        from analysis import bridge
        data = load_snapshot((ROOT / 'data/jolts_annual.csv').read_bytes())
        result = bridge(data, 2022, 2025)
        self.assertEqual(result['national']['change_k'], -4089)
        self.assertEqual(result['sectors'][0]['group_name'], 'Professional and business services')
        self.assertEqual(result['sectors'][0]['change_k'], -899)
        self.assertEqual(len(result['sectors']), 11)
        self.assertEqual(sum(r['change_k'] for r in result['sectors']) + result['residual_change_k'], -4089)

    def test_offset_has_negative_share_when_national_level_decreases(self):
        from analysis import bridge
        data = load_snapshot((ROOT / 'data/jolts_annual.csv').read_bytes())
        result = bridge(data, 2024, 2025)
        sector = next(r for r in result['sectors'] if r['group_name'] == 'Trade, transportation, and utilities')
        self.assertEqual(sector['change_k'], 57)
        self.assertLess(sector['share_of_national_change_pct'], 0)

    def test_cli_rebuild(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)
            subprocess.run([sys.executable, str(ROOT / 'analysis.py'), '--out', work], check=True)
            payload = json.loads((path / 'results.json').read_text(encoding='utf-8'))
            self.assertEqual(payload['annual_national'][1]['openings_k'], 11178)
            self.assertIn('2022', (path / 'sector-changes.svg').read_text(encoding='utf-8'))
            self.assertTrue((path / 'sector-changes.csv').is_file())

    def test_broken_asset_hash_is_rejected(self):
        from acquire import verified
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            verified(b'%PDF-not-the-release', '2' * 64)

    def test_extracts_five_cells_and_rejects_duplicate_group(self):
        from acquire import parse_table
        heading = 'Table 15. Annual average job openings levels by industry and region, not seasonally adjusted1\n[in thousands]\nIndustry and region 2021 2022 2023 2024 2025\n'
        line = 'Total.............. 9,984 11,178 9,268 7,660 7,089\n'
        self.assertEqual(parse_table(heading + line + '\f', 15, ('Total',)), {'Total': ['9984', '11178', '9268', '7660', '7089']})
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            parse_table(heading + line + line + '\f', 15, ('Total',))
