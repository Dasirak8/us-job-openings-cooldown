import unittest

from analysis import ROOT, load_snapshot


class SnapshotTests(unittest.TestCase):
    def test_release_covers_every_year_for_every_group(self):
        rows = load_snapshot((ROOT / 'data/jolts_annual.csv').read_bytes())
        self.assertEqual(len(rows), 65)
        self.assertEqual(next(r[2:] for r in rows if r[:2] == ('Total', 2025)), (7089, 43))

    def test_rows_with_duplicate_group_year_are_rejected(self):
        source = (ROOT / 'data/jolts_annual.csv').read_bytes()
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            load_snapshot(source + source.splitlines()[1] + b'\n')

    def test_missing_year_is_not_imputed(self):
        source = (ROOT / 'data/jolts_annual.csv').read_bytes().splitlines(keepends=True)
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            load_snapshot(b''.join(source[:-1]))

    def test_bad_rate_is_rejected(self):
        source = (ROOT / 'data/jolts_annual.csv').read_bytes()
        with self.assertRaisesRegex(ValueError, 'Range'):
            load_snapshot(source.replace(b',9984,6.4', b',9984,101.0', 1))
