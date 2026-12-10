-- One row per non-overlapping sector plus the published national total.
-- Dates are bound, not interpolated. Rates are stored in tenths of a point.
WITH changes AS (
    SELECT b.group_name, b.openings_k AS start_k, e.openings_k AS end_k,
           e.openings_k - b.openings_k AS change_k,
           e.rate_tenths - b.rate_tenths AS rate_change_tenths
    FROM annual AS b
    JOIN annual AS e USING (group_name)
    WHERE b.year = :start AND e.year = :end AND b.group_name <> 'Total private'
), national AS (
    SELECT change_k FROM changes WHERE group_name = 'Total'
)
SELECT c.*, CASE WHEN c.group_name <> 'Total'
                 THEN 100.0 * c.change_k / NULLIF(n.change_k, 0)
            END AS share_of_national_change_pct
FROM changes AS c CROSS JOIN national AS n
ORDER BY (c.group_name = 'Total') DESC, c.change_k, c.group_name;
