# U.S. Job Openings Cooldown

**Which sectors accounted for the decline in U.S. job openings, and did the same sectors lead the decline in the last year of the study?**

Annual average openings fell from **11.178 million in 2022 to 7.089 million in 2025** (−4.089 million, **−36.6%**). The published openings rate fell from **6.8% to 4.3%**. Professional and business services accounted for the largest decline (−899,000 openings), but it did not lead the decline from 2024 to 2025.[1][2]

![Two aligned charts comparing sector changes in annual average openings. Professional and business services had the largest decline from 2022 to 2025, and private education and health services led from 2024 to 2025.](reports/sector-changes.svg)

## Explore the data

[Download the interactive dashboard](reports/dashboard.html) using GitHub’s **Download raw file** button, then open it in your browser. It works offline, with nothing to install. Choose any two years from 2021–2025, rank sectors by changes in opening counts or in percentage points, and select a sector to see all five annual readings. **Download CSV** exports the national and sector comparisons for the selected years, with opening counts and rates in separate columns.

Try **2024 → 2025** to see the offset from trade, transportation, and utilities. Switch to **Rate change** to compare sectors on a percentage-point basis instead of by their change in number of openings.

## What changed

| Measure | 2022 → 2025 | 2024 → 2025 |
|---|---:|---:|
| U.S. job openings | −4,089,000 | −571,000 |
| U.S. job openings rate | −2.5 percentage points | −0.3 percentage points |
| Largest sector decline | Professional and business services (−899,000) | Private education and health services (−190,000) |

- **Four sectors accounted for 69.7% of the 2022–2025 decline:** professional and business services, trade/transportation/utilities, private education and health services, and leisure and hospitality.[1][2]
- **The national headline hid a sector rebound.** From 2024 to 2025 openings rose by 57,000 in trade, transportation, and utilities even as the U.S. total fell by 571,000.[1][2]
- **A large decline does not mean a low openings rate.** Private education and health services fell by 620,000 openings from 2022 to 2025 but ended at a 5.4% rate, above the 4.3% national rate.[1][2]

For workforce planning, use the national trend for context and the relevant sector rate as a benchmark. Neither is a local hiring forecast.

## How it works

- The 65-row input is a balanced panel: 13 published groups × 5 years (2021–2025), not seasonally adjusted. One row represents a published national or sector annual average. The March 13, 2026 data vintage is fixed; later revisions are out of scope.[1][2]
- `acquire.py` verifies a locked BLS release PDF hosted by FRASER, extracts scoped figures from tables 15 and 16, and validates the group/year roster. The raw PDF is not committed. The checked-in [snapshot](data/jolts_annual.csv) is sufficient for offline analysis.[2]
- [SQLite](sql/bridge.sql) pairs each sector’s endpoints and sorts changes in opening counts (largest decline first). Contributions are signed sector changes divided by the **published national** change. A positive sector change is an offset when the national total falls. `Total private` is in the snapshot for context, but is excluded from the bridge because the private sectors are already listed individually.
- Rates are published separately. BLS divides the sum of monthly openings by the sum of monthly employment plus openings. Rates are not summed across sectors or averaged across months by this project. Openings are a stock, not annual hires, postings or layoffs.[1][2]
- The national total differs from the sum of sector levels by 0 in 2022, −2,000 in 2024 and 0 in 2025. The corresponding reconciliation residual is 0 in the main bridge and +2,000 in the one-year bridge; it is kept in JSON rather than assigned to a sector. These are rounded survey estimates, and the project does not test for statistical significance or infer causes.[1][2]

Get the [sector breakdown (CSV)](reports/sector-changes.csv) or the [national series and reconciliation (JSON)](reports/results.json). CSV `*_k` fields are thousands; `rate_change_tenths` is in tenths of a percentage point (−25 means −2.5 points).

## Reproduce

Python 3.11 or newer; no Python packages needed for the offline build. From the repository root:

```sh
python -m unittest discover -s tests -v
python analysis.py
```

This regenerates the four `reports/` artifacts (including the dashboard) under `build/`. To regenerate the input as well, install Poppler (`pdftotext` on PATH) and run:

```sh
python acquire.py
python analysis.py --snapshot build/jolts_annual.csv --out build/replay
```

Snapshot SHA-256: `fb94506c3a0a13014eca5121e8aa64cf960dc30635df9d5de52b08f9dec67e10`. The hash for the FRASER PDF is recorded in `acquire.py`. The copy in FRASER is pinned; byte parity with the BLS-hosted PDF is not asserted.

## Sources

[1] https://www.bls.gov/news.release/archives/jolts_03132026.htm
[2] https://fraser.stlouisfed.org/files/docs/releases/jolts/jolts_20260313.pdf
