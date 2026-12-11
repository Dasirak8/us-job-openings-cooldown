"""Validate the pinned annual panel and calculate a reconciled change bridge."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
from contextlib import closing
from decimal import Decimal, InvalidOperation
from html import escape
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
YEARS = (2021, 2022, 2023, 2024, 2025)
GROUPS = (
    "Total", "Total private", "Mining and logging", "Construction", "Manufacturing",
    "Trade, transportation, and utilities", "Information", "Financial activities",
    "Professional and business services", "Private education and health services",
    "Leisure and hospitality", "Other services", "Government",
)
FIELDS = ("group_name", "year", "openings_k", "openings_rate_pct")


def load_snapshot(payload):
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8"), newline=""))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("Unexpected snapshot header")
    rows = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("Unexpected snapshot row shape")
        try:
            group, year = row["group_name"], int(row["year"])
            level = int(row["openings_k"])
            rate = Decimal(row["openings_rate_pct"])
        except (ValueError, InvalidOperation) as exc:
            raise ValueError("Invalid numeric field") from exc
        if group not in GROUPS or year not in YEARS:
            raise ValueError(f"Unexpected group/year: {group}/{year}")
        if (group, year) in rows:
            raise ValueError(f"Duplicate observation: {group}/{year}")
        if level < 0 or not rate.is_finite() or not 0 <= rate <= 100 or (rate * 10) % 1:
            raise ValueError("Range or precision error in level/rate")
        rows[group, year] = (level, int(rate * 10))
    if len(rows) != len(GROUPS) * len(YEARS):
        raise ValueError("Incomplete group/year panel")
    return [(group, year, *rows[group, year]) for group in GROUPS for year in YEARS]


def bridge(rows, start, end):
    """Return ranked sector changes and a residual against the published total."""
    if start not in YEARS or end not in YEARS or start >= end:
        raise ValueError('Choose two ordered years in the panel')
    with closing(sqlite3.connect(':memory:')) as con:
        con.row_factory = sqlite3.Row
        con.execute('''CREATE TABLE annual (
            group_name TEXT NOT NULL, year INTEGER NOT NULL,
            openings_k INTEGER NOT NULL, rate_tenths INTEGER NOT NULL,
            PRIMARY KEY(group_name, year))''')
        con.executemany('INSERT INTO annual VALUES (?, ?, ?, ?)', rows)
        query = (ROOT / 'sql/bridge.sql').read_text(encoding='utf-8')
        results = [dict(r) for r in con.execute(query, {'start': start, 'end': end})]
    national, *sectors = results
    return {
        'start_year': start, 'end_year': end, 'national': national, 'sectors': sectors,
        'residual_start_k': national['start_k'] - sum(r['start_k'] for r in sectors),
        'residual_end_k': national['end_k'] - sum(r['end_k'] for r in sectors),
        'residual_change_k': national['change_k'] - sum(r['change_k'] for r in sectors),
    }


def chart(periods):
    """Render a two-window comparison with independently labeled panel scales."""
    baseline, recent = periods
    recent_by_name = {r['group_name']: r['change_k'] for r in recent['sectors']}
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="940" height="610" viewBox="0 0 940 610" role="img" aria-labelledby="title desc">',
           '<title id="title">Which sectors accounted for the U.S. job openings cooldown?</title>',
           '<desc id="desc">A ranked bar chart of changes in annual average job openings by sector for 2022 to 2025 and 2024 to 2025. The two periods use different scales. The values are also available in the repository CSV.</desc>',
           '<rect width="940" height="610" fill="#faf8f1"/>',
           '<g font-family="Georgia, serif" fill="#172725">',
           '<text x="30" y="64" font-size="31">Where U.S. job openings fell</text></g>',
           '<g font-family="Verdana, sans-serif" fill="#283c39" font-size="13">',
           '<text x="30" y="34" font-weight="bold" letter-spacing="2">U.S. LABOR MARKET / JOLTS</text>',
           '<text x="30" y="94">Change in annual average openings, thousands. Panels use different scales.</text>']
    for heading, x, axis, scale, ticks in [
        ('2022–2025', 329, 625, .24, (-1000, -500, 0)),
        ('2024–2025', 700, 864, .52, (-200, -100, 0)),
    ]:
        svg.append(f'<text x="{x}" y="134" font-weight="bold" font-size="17">{heading}</text>')
        for tick in ticks:
            position = axis + tick * scale
            stroke = '#576964' if tick == 0 else '#d7dbd1'
            svg.extend([f'<line x1="{position}" y1="162" x2="{position}" y2="536" stroke="{stroke}"/>',
                        f'<text x="{position}" y="156" text-anchor="middle" font-size="11">{tick:+,}</text>'.replace('>+0<', '>0<')])
    for i, row in enumerate(baseline['sectors']):
        y = 185 + 33 * i
        name = row['group_name']
        svg.append(f'<text x="30" y="{y}">{escape(name)}</text>')
        for value, axis, scale in [(row['change_k'], 625, .24), (recent_by_name[name], 864, .52)]:
            end = axis + value * scale
            color = '#1c6e65' if value <= 0 else '#ae572d'
            svg.extend([f'<rect x="{min(end, axis):.2f}" y="{y-11}" width="{abs(value*scale):.2f}" height="13" fill="{color}"/>',
                        f'<text x="{axis + (5 if value <= 0 else -5)}" y="{y}" '
                        f'text-anchor="{"start" if value <= 0 else "end"}" font-size="12">{value:+,}</text>'])
    n1, n2 = (p['national']['change_k'] for p in periods)
    svg.extend([f'<text x="30" y="566" font-weight="bold">Published national change: {n1:+,}k (2022–2025) · {n2:+,}k (2024–2025)</text>',
                '<text x="30" y="589" font-size="11">Source: BLS JOLTS, March 13, 2026 release, Table 15. Sector totals can differ slightly from the published total.</text>',
                '</g></svg>'])
    return '\n'.join(svg) + '\n'


def render_dashboard(rows, snapshot_sha256):
    """Embed the checked data and local assets into one offline report."""
    series = {name: [] for name in GROUPS if name != 'Total private'}
    # load_snapshot orders each group by increasing year.
    for name, _, level, rate_tenths in rows:
        if name in series:
            series[name].append([level, rate_tenths])
    data = {
        'years': YEARS, 'series': series, 'source_snapshot_sha256': snapshot_sha256,
        'comparisons': [bridge(rows, start, end) for start, end in combinations(YEARS, 2)],
    }
    assets = ROOT / 'dashboard'
    slots = {
        'css': (assets / 'style.css').read_text(encoding='utf-8'),
        'js': (assets / 'explorer.js').read_text(encoding='utf-8'),
        'data': json.dumps(data, separators=(',', ':')).replace('<', chr(92) + 'u003c'),
    }
    template = (assets / 'template.html').read_text(encoding='utf-8')
    return re.sub(r'/[*] INCLUDE:(css|js|data) [*]/', lambda m: slots[m[1]], template)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--snapshot', type=Path, default=ROOT / 'data/jolts_annual.csv')
    cli.add_argument('--out', type=Path, default=ROOT / 'build')
    args = cli.parse_args()
    payload = args.snapshot.read_bytes()
    rows = load_snapshot(payload)
    periods = [bridge(rows, 2022, 2025), bridge(rows, 2024, 2025)]
    results = {
        'source_snapshot_sha256': hashlib.sha256(payload).hexdigest(),
        'panel_rows': len(rows),
        'annual_national': [{'year': y, 'openings_k': k, 'rate_tenths': r}
                            for name, y, k, r in rows if name == 'Total'],
        'periods': periods,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')
    (args.out / 'sector-changes.svg').write_text(chart(periods), encoding='utf-8', newline='\n')
    dashboard = render_dashboard(rows, results['source_snapshot_sha256'])
    (args.out / 'dashboard.html').write_text(dashboard, encoding='utf-8', newline='\n')
    with (args.out / 'sector-changes.csv').open('w', newline='', encoding='utf-8') as output:
        keys = ('start_year', 'end_year', *periods[0]['national'].keys())
        writer = csv.DictWriter(output, fieldnames=keys, lineterminator='\n')
        writer.writeheader()
        for p in periods:
            for item in [p['national'], *p['sectors']]:
                writer.writerow(dict(start_year=p['start_year'], end_year=p['end_year'], **item))
    print(f'Built {len(rows)} rows and {len(periods)} reconciled periods in {args.out}')


if __name__ == '__main__':
    main()
