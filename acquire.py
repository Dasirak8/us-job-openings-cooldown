"""Rebuild the annual snapshot from the locked BLS release PDF (FRASER copy)."""
import argparse
import csv
import hashlib
import io
import re
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from analysis import FIELDS, GROUPS, YEARS, load_snapshot

URL = 'https://fraser.stlouisfed.org/files/docs/releases/jolts/jolts_20260313.pdf'
SHA256 = '99267ce618e79624ddf6a12cf30695e987ac7f7cf0161213337de830d58d308b'
MAX_BYTES = 4_000_000


def verified(payload, sha256):
    if hashlib.sha256(payload).hexdigest() != sha256:
        raise ValueError('SHA-256 mismatch; the pinned PDF was not used')
    return payload


def acquire_pdf(cache):
    if cache.exists():
        with cache.open('rb') as handle:
            return verified(handle.read(MAX_BYTES + 1), SHA256)
    request = Request(URL, headers={'User-Agent': 'JOLTS-Portfolio/1.0', 'Accept': 'application/pdf'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as source:
                payload = verified(source.read(MAX_BYTES + 1), SHA256)
            break
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)
    else:
        raise RuntimeError('PDF download did not complete')
    cache.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(payload)
    try:
        temporary.replace(cache)
    finally:
        temporary.unlink(missing_ok=True)
    return payload


def parse_table(text, number, groups):
    measure, unit = {15: ('levels', 'in thousands'), 16: ('rates', 'percent')}[number]
    heading = f'Table {number}. Annual average job openings {measure} by industry and region, not seasonally adjusted1'
    pages = [page for page in text.split('\f') if page.startswith(heading + '\n')]
    columns = f'[{unit}]\nIndustry and region ' + ' '.join(map(str, YEARS)) + '\n'
    if len(pages) != 1 or columns not in pages[0]:
        raise ValueError(f'Missing or changed table {number} layout')
    values = {}
    pattern = r'[0-9][0-9,]*' if number == 15 else r'[0-9]+\.[0-9]'
    for line in pages[0].splitlines():
        if '...' not in line:
            continue
        label, _, cells = line.partition('...')
        label = label.strip()
        if label not in groups:
            continue
        if label in values:
            raise ValueError(f'Duplicate group in table {number}: {label}')
        cells = cells.lstrip('. ').split()
        if len(cells) != len(YEARS) or any(not re.fullmatch(pattern, c) for c in cells):
            raise ValueError(f'Invalid cell layout in table {number}: {label}')
        values[label] = [c.replace(',', '') for c in cells]
    if set(values) != set(groups):
        raise ValueError(f'Missing groups in table {number}: {set(groups) - set(values)}')
    return values


def snapshot_from_pdf(pdf):
    text = subprocess.run(['pdftotext', '-raw', '-enc', 'UTF-8', str(pdf), '-'],
                          check=True, capture_output=True, encoding='utf-8', timeout=30).stdout
    levels = parse_table(text, 15, GROUPS)
    rates = parse_table(text, 16, GROUPS)
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows((group, year, levels[group][i], rates[group][i])
                     for group in GROUPS for i, year in enumerate(YEARS))
    snapshot = output.getvalue().encode('utf-8')
    load_snapshot(snapshot)
    return snapshot


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--cache', type=Path, default=Path('.cache/jolts_20260313.pdf'))
    cli.add_argument('--out', type=Path, default=Path('build/jolts_annual.csv'))
    args = cli.parse_args()
    acquire_pdf(args.cache)
    snapshot = snapshot_from_pdf(args.cache)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(snapshot)
    print(f'{args.out}: SHA-256 {hashlib.sha256(snapshot).hexdigest()}')


if __name__ == '__main__':
    main()
