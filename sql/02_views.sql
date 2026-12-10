-- =====================================================================
-- Byggkonkurser - analysis views
-- =====================================================================

DROP VIEW IF EXISTS vw_construction_quarterly;
DROP VIEW IF EXISTS vw_bankruptcies_region_yearly;
DROP VIEW IF EXISTS vw_construction_monthly;
DROP VIEW IF EXISTS vw_housing_starts_quarterly;
DROP VIEW IF EXISTS vw_confidence_monthly;
DROP VIEW IF EXISTS vw_cost_index_monthly;
DROP VIEW IF EXISTS vw_policy_rate_monthly;


-- Policy rate per month: average over banking days + rate at month end
CREATE VIEW vw_policy_rate_monthly AS
WITH daily AS (
    SELECT
        date(rate_date, 'start of month') AS month_date,
        rate_date,
        policy_rate,
        ROW_NUMBER() OVER (
            PARTITION BY date(rate_date, 'start of month')
            ORDER BY rate_date DESC
        ) AS rn_from_end
    FROM fact_policy_rate_daily
)
SELECT
    month_date,
    ROUND(AVG(policy_rate), 3)                          AS avg_policy_rate,
    MAX(CASE WHEN rn_from_end = 1 THEN policy_rate END) AS end_policy_rate
FROM daily
GROUP BY month_date;


-- Construction cost index (total) with year-over-year change
CREATE VIEW vw_cost_index_monthly AS
SELECT
    month_date,
    index_value AS cost_index_total,
    ROUND(
        100.0 * (index_value / LAG(index_value, 12) OVER (ORDER BY month_date) - 1),
        2
    ) AS cost_index_yoy_pct
FROM fact_construction_cost_index
WHERE cost_type_code = 'TOTAL';


-- Business confidence for construction as one column per indicator
CREATE VIEW vw_confidence_monthly AS
SELECT
    month_date,
    MAX(CASE WHEN indicator_code = 'BBYG'   THEN confidence_index END) AS confidence_construction,
    MAX(CASE WHEN indicator_code = 'B41000' THEN confidence_index END) AS confidence_buildings,
    MAX(CASE WHEN indicator_code = 'B42000' THEN confidence_index END) AS confidence_civil_engineering,
    MAX(CASE WHEN indicator_code = 'B43000' THEN confidence_index END) AS confidence_specialised_trades
FROM fact_business_confidence_monthly
GROUP BY month_date;


-- Housing starts for the whole of Sweden per quarter
CREATE VIEW vw_housing_starts_quarterly AS
WITH country AS (
    SELECT
        quarter_date,
        SUM(housing_starts)                                                   AS housing_starts,
        SUM(CASE WHEN house_type_code = 'FLERBO' THEN housing_starts END)     AS starts_multi_dwelling,
        SUM(CASE WHEN house_type_code <> 'FLERBO' THEN housing_starts END)    AS starts_small_houses,
        SUM(housing_completions)                                              AS housing_completions
    FROM fact_housing_starts_quarterly
    WHERE region_code = '00'
    GROUP BY quarter_date
)
SELECT
    quarter_date,
    housing_starts,
    starts_multi_dwelling,
    starts_small_houses,
    housing_completions,
    -- Rolling four quarters = a full year, without seasonal swings
    CASE WHEN COUNT(*) OVER w4 = 4 THEN SUM(housing_starts) OVER w4 END AS rolling_4q_housing_starts
FROM country
WINDOW w4 AS (ORDER BY quarter_date ROWS BETWEEN 3 PRECEDING AND CURRENT ROW);


-- One row per month: construction bankruptcies + macro drivers
CREATE VIEW vw_construction_monthly AS
WITH construction AS (
    SELECT f.month_date, f.bankruptcies, f.affected_employees
    FROM fact_bankruptcies_monthly AS f
    JOIN dim_industry AS d ON d.industry_code = f.industry_code
    WHERE d.is_construction = 1
),
all_industries AS (
    SELECT month_date, SUM(bankruptcies) AS bankruptcies_all
    FROM fact_bankruptcies_monthly
    GROUP BY month_date
),
combined AS (
    SELECT
        c.month_date,
        c.bankruptcies,
        c.affected_employees,
        a.bankruptcies_all,
        -- Rolling 12 months removes seasonality (e.g. low July figures)
        CASE WHEN COUNT(*) OVER w12 = 12
             THEN SUM(c.bankruptcies) OVER w12 END AS rolling_12m_bankruptcies,
        CASE WHEN COUNT(*) OVER w12 = 12
             THEN SUM(a.bankruptcies_all) OVER w12 END AS rolling_12m_bankruptcies_all
    FROM construction AS c
    JOIN all_industries AS a ON a.month_date = c.month_date
    WINDOW w12 AS (ORDER BY c.month_date ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
)
SELECT
    cb.month_date,
    CAST(strftime('%Y', cb.month_date) AS INTEGER) AS year,
    CAST(strftime('%m', cb.month_date) AS INTEGER) AS month,
    cb.bankruptcies,
    cb.affected_employees,
    cb.bankruptcies_all,
    ROUND(100.0 * cb.bankruptcies / NULLIF(cb.bankruptcies_all, 0), 1) AS construction_share_pct,
    cb.rolling_12m_bankruptcies,
    ROUND(
        100.0 * (cb.rolling_12m_bankruptcies * 1.0
                 / LAG(cb.rolling_12m_bankruptcies, 12) OVER (ORDER BY cb.month_date) - 1),
        1
    ) AS rolling_12m_yoy_pct,
    ci.cost_index_total,
    ci.cost_index_yoy_pct,
    pr.avg_policy_rate,
    pr.end_policy_rate,
    cf.confidence_construction
FROM combined AS cb
LEFT JOIN vw_cost_index_monthly  AS ci ON ci.month_date = cb.month_date
LEFT JOIN vw_policy_rate_monthly AS pr ON pr.month_date = cb.month_date
LEFT JOIN vw_confidence_monthly  AS cf ON cf.month_date = cb.month_date;


-- One row per quarter: bankruptcies, housing starts and the other drivers.
-- Housing starts are only published per quarter, so this is the level
-- where all drivers can be compared side by side.
CREATE VIEW vw_construction_quarterly AS
WITH monthly AS (
    SELECT
        date(month_date, 'start of month',
             '-' || ((CAST(strftime('%m', month_date) AS INTEGER) - 1) % 3) || ' months') AS quarter_date,
        bankruptcies,
        avg_policy_rate,
        cost_index_yoy_pct,
        confidence_construction
    FROM vw_construction_monthly
),
quarterly AS (
    SELECT
        quarter_date,
        COUNT(*)                                AS months_in_data,
        SUM(bankruptcies)                       AS bankruptcies,
        ROUND(AVG(avg_policy_rate), 3)          AS avg_policy_rate,
        ROUND(AVG(cost_index_yoy_pct), 2)       AS cost_index_yoy_pct,
        ROUND(AVG(confidence_construction), 1)  AS confidence_construction
    FROM monthly
    GROUP BY quarter_date
)
SELECT
    q.quarter_date,
    strftime('%Y', q.quarter_date) || 'Q'
        || ((CAST(strftime('%m', q.quarter_date) AS INTEGER) + 2) / 3) AS quarter_label,
    q.months_in_data,
    q.bankruptcies,
    CASE WHEN COUNT(*) OVER w4 = 4 AND MIN(q.months_in_data) OVER w4 = 3
         THEN SUM(q.bankruptcies) OVER w4 END AS rolling_4q_bankruptcies,
    h.housing_starts,
    h.rolling_4q_housing_starts,
    q.avg_policy_rate,
    q.cost_index_yoy_pct,
    q.confidence_construction
FROM quarterly AS q
LEFT JOIN vw_housing_starts_quarterly AS h ON h.quarter_date = q.quarter_date
WINDOW w4 AS (ORDER BY q.quarter_date ROWS BETWEEN 3 PRECEDING AND CURRENT ROW);


-- Construction bankruptcies per region and year, on both county and
-- municipality level, with housing starts for the same region and year.
CREATE VIEW vw_bankruptcies_region_yearly AS
WITH municipality AS (
    SELECT
        CAST(strftime('%Y', f.month_date) AS INTEGER) AS year,
        f.region_code,
        SUM(f.bankruptcies) AS bankruptcies
    FROM fact_bankruptcies_construction_detail AS f
    GROUP BY 1, 2
),
county AS (
    SELECT m.year, r.county_code AS region_code, SUM(m.bankruptcies) AS bankruptcies
    FROM municipality AS m
    JOIN dim_region AS r ON r.region_code = m.region_code
    GROUP BY 1, 2
),
housing AS (
    SELECT
        CAST(strftime('%Y', quarter_date) AS INTEGER) AS year,
        region_code,
        SUM(housing_starts) AS housing_starts
    FROM fact_housing_starts_quarterly
    GROUP BY 1, 2
),
months AS (
    SELECT year, COUNT(*) AS months_in_data
    FROM vw_construction_monthly
    GROUP BY year
),
combined AS (
    SELECT year, region_code, bankruptcies FROM municipality
    UNION ALL
    SELECT year, region_code, bankruptcies FROM county
)
SELECT
    c.year,
    mo.months_in_data,
    c.region_code,
    r.region_name,
    r.region_level,
    r.county_code,
    cn.region_name AS county_name,
    c.bankruptcies,
    h.housing_starts
FROM combined AS c
JOIN dim_region   AS r  ON r.region_code  = c.region_code
LEFT JOIN dim_region AS cn ON cn.region_code = r.county_code
LEFT JOIN housing AS h  ON h.region_code  = c.region_code AND h.year = c.year
LEFT JOIN months  AS mo ON mo.year        = c.year;
