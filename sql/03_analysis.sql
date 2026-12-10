-- =====================================================================
-- Byggkonkurser - analysis queries
-- Each query starts with a "-- name:" line so src/run_analysis.py can
-- run them one by one. They also work in DB Browser for SQLite.
-- =====================================================================


-- name: Q1 Construction bankruptcies per year, change and share of all bankruptcies
-- The latest year is usually incomplete, so we also compare year-to-date
-- (the same months every year) to get a fair comparison.
WITH latest AS (
    SELECT MAX(month) AS last_month
    FROM vw_construction_monthly
    WHERE year = (SELECT MAX(year) FROM vw_construction_monthly)
),
yearly AS (
    SELECT
        v.year,
        COUNT(*)                   AS months_in_data,
        SUM(v.bankruptcies)        AS bankruptcies,
        SUM(v.affected_employees)  AS affected_employees,
        SUM(v.bankruptcies_all)    AS bankruptcies_all,
        SUM(CASE WHEN v.month <= l.last_month THEN v.bankruptcies END) AS ytd_bankruptcies
    FROM vw_construction_monthly AS v
    CROSS JOIN latest AS l
    GROUP BY v.year
)
SELECT
    year,
    months_in_data,
    bankruptcies,
    -- Full-year change only when both years are complete
    CASE WHEN months_in_data = 12
          AND LAG(months_in_data) OVER (ORDER BY year) = 12
         THEN ROUND(100.0 * (bankruptcies * 1.0
                    / LAG(bankruptcies) OVER (ORDER BY year) - 1), 1)
    END AS yoy_change_pct,
    ytd_bankruptcies,
    ROUND(100.0 * (ytd_bankruptcies * 1.0
          / LAG(ytd_bankruptcies) OVER (ORDER BY year) - 1), 1) AS ytd_change_pct,
    affected_employees,
    ROUND(100.0 * bankruptcies / bankruptcies_all, 1) AS share_of_all_pct
FROM yearly
ORDER BY year;


-- name: Q2 Which part of construction goes bankrupt? (SNI 41 buildings, 42 civil engineering, 43 specialised trades)
SELECT
    f.year,
    f.sni_code,
    d.sni_name,
    f.bankruptcies,
    ROUND(100.0 * f.bankruptcies
          / SUM(f.bankruptcies) OVER (PARTITION BY f.year), 1) AS share_of_construction_pct,
    ROUND(1.0 * f.affected_employees / NULLIF(f.bankruptcies, 0), 1) AS employees_per_bankruptcy
FROM fact_bankruptcies_yearly_sni AS f
JOIN dim_sni_division AS d ON d.sni_code = f.sni_code
WHERE d.is_construction = 1
ORDER BY f.year, f.sni_code;


-- name: Q3 Seasonality - average construction bankruptcies per calendar month
SELECT
    month,
    ROUND(AVG(bankruptcies), 1) AS avg_bankruptcies,
    MIN(bankruptcies)           AS min_bankruptcies,
    MAX(bankruptcies)           AS max_bankruptcies
FROM vw_construction_monthly
GROUP BY month
ORDER BY month;


-- name: Q4 Peak periods - top 10 months by rolling 12-month bankruptcies
SELECT
    month_date,
    rolling_12m_bankruptcies,
    rolling_12m_yoy_pct,
    avg_policy_rate,
    cost_index_yoy_pct
FROM vw_construction_monthly
WHERE rolling_12m_bankruptcies IS NOT NULL
ORDER BY rolling_12m_bankruptcies DESC
LIMIT 10;


-- name: Q5 Lead-lag - correlation between drivers N months earlier and rolling 12-month bankruptcies
-- Pearson correlation written out in SQL:
--   r = (E[xy] - E[x]E[y]) / (sd(x) * sd(y))
-- Correlation is not causation - this is a first look, not a model.
WITH base AS (
    SELECT month_date, rolling_12m_bankruptcies AS y, avg_policy_rate, cost_index_yoy_pct
    FROM vw_construction_monthly
),
lags (lag_months) AS (
    VALUES (0), (6), (12), (18), (24)
),
pairs AS (
    SELECT
        l.lag_months,
        b.y,
        earlier.avg_policy_rate     AS x_rate,
        earlier.cost_index_yoy_pct  AS x_cost
    FROM lags AS l
    JOIN base AS b
    JOIN base AS earlier
      ON earlier.month_date = date(b.month_date, '-' || l.lag_months || ' months')
    WHERE b.y IS NOT NULL
      AND earlier.avg_policy_rate IS NOT NULL
      AND earlier.cost_index_yoy_pct IS NOT NULL
)
SELECT
    lag_months,
    COUNT(*) AS n_months,
    ROUND(
        (AVG(x_rate * y) - AVG(x_rate) * AVG(y))
        / (sqrt(AVG(x_rate * x_rate) - AVG(x_rate) * AVG(x_rate))
           * sqrt(AVG(y * y) - AVG(y) * AVG(y))),
        2
    ) AS corr_policy_rate,
    ROUND(
        (AVG(x_cost * y) - AVG(x_cost) * AVG(y))
        / (sqrt(AVG(x_cost * x_cost) - AVG(x_cost) * AVG(x_cost))
           * sqrt(AVG(y * y) - AVG(y) * AVG(y))),
        2
    ) AS corr_cost_index_yoy
FROM pairs
GROUP BY lag_months
ORDER BY lag_months;


-- name: Q6 Average size of bankrupt firms - construction vs all industries
WITH yearly AS (
    SELECT
        CAST(strftime('%Y', f.month_date) AS INTEGER) AS year,
        SUM(CASE WHEN d.is_construction = 1 THEN f.bankruptcies END)       AS construction_bankruptcies,
        SUM(CASE WHEN d.is_construction = 1 THEN f.affected_employees END) AS construction_employees,
        SUM(f.bankruptcies)       AS all_bankruptcies,
        SUM(f.affected_employees) AS all_employees
    FROM fact_bankruptcies_monthly AS f
    JOIN dim_industry AS d ON d.industry_code = f.industry_code
    GROUP BY 1
)
SELECT
    year,
    ROUND(1.0 * construction_employees / construction_bankruptcies, 2) AS construction_employees_per_bankruptcy,
    ROUND(1.0 * all_employees / all_bankruptcies, 2)                   AS all_employees_per_bankruptcy
FROM yearly
ORDER BY year;


-- name: Q7 Lead-lag (quarterly) - change in housing starts, policy rate and confidence N quarters earlier vs change in bankruptcies
-- Housing starts are only published per quarter, so this runs on quarters.
-- We correlate CHANGES (this year vs last year), not levels: levels that both
-- drift upwards over 17 years can look related even when they are not.
--   y            = change in rolling 4-quarter bankruptcies vs a year earlier (%)
--   x_housing    = change in rolling 4-quarter housing starts vs a year earlier (%)
--   x_rate       = change in policy rate vs a year earlier (percentage points)
--   x_confidence = confidence indicator level (100 = normal)
WITH quarterly AS (
    SELECT quarter_date, rolling_4q_bankruptcies, rolling_4q_housing_starts,
           avg_policy_rate, confidence_construction
    FROM vw_construction_quarterly
),
changes AS (
    SELECT
        quarter_date,
        100.0 * (rolling_4q_bankruptcies * 1.0
                 / LAG(rolling_4q_bankruptcies, 4) OVER (ORDER BY quarter_date) - 1)   AS y,
        100.0 * (rolling_4q_housing_starts * 1.0
                 / LAG(rolling_4q_housing_starts, 4) OVER (ORDER BY quarter_date) - 1) AS x_housing,
        avg_policy_rate - LAG(avg_policy_rate, 4) OVER (ORDER BY quarter_date)          AS x_rate,
        confidence_construction                                                         AS x_confidence
    FROM quarterly
),
lags (lag_quarters) AS (
    VALUES (0), (2), (4), (6), (8)
),
pairs AS (
    SELECT l.lag_quarters, c.y, earlier.x_housing, earlier.x_rate, earlier.x_confidence
    FROM lags AS l
    JOIN changes AS c
    JOIN changes AS earlier
      ON earlier.quarter_date = date(c.quarter_date, '-' || (3 * l.lag_quarters) || ' months')
    WHERE c.y IS NOT NULL
      AND earlier.x_housing IS NOT NULL
      AND earlier.x_rate IS NOT NULL
      AND earlier.x_confidence IS NOT NULL
)
SELECT
    lag_quarters,
    lag_quarters * 3 AS lag_months,
    COUNT(*)         AS n_quarters,
    ROUND((AVG(x_housing * y) - AVG(x_housing) * AVG(y))
          / (sqrt(AVG(x_housing * x_housing) - AVG(x_housing) * AVG(x_housing))
             * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2)          AS corr_housing_starts_change,
    ROUND((AVG(x_rate * y) - AVG(x_rate) * AVG(y))
          / (sqrt(AVG(x_rate * x_rate) - AVG(x_rate) * AVG(x_rate))
             * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2)          AS corr_policy_rate_change,
    ROUND((AVG(x_confidence * y) - AVG(x_confidence) * AVG(y))
          / (sqrt(AVG(x_confidence * x_confidence) - AVG(x_confidence) * AVG(x_confidence))
             * sqrt(AVG(y * y) - AVG(y) * AVG(y))), 2)          AS corr_confidence
FROM pairs
GROUP BY lag_quarters
ORDER BY lag_quarters;


-- name: Q8 Counties - construction bankruptcies before (2019-2021) vs during the crisis (2023-2025)
WITH periods AS (
    SELECT
        region_code,
        region_name,
        AVG(CASE WHEN year BETWEEN 2019 AND 2021 THEN bankruptcies END) AS avg_before,
        AVG(CASE WHEN year BETWEEN 2023 AND 2025 THEN bankruptcies END) AS avg_crisis
    FROM vw_bankruptcies_region_yearly
    WHERE region_level = 'county'
    GROUP BY region_code, region_name
)
SELECT
    region_name                                              AS county,
    ROUND(avg_before, 1)                                     AS avg_per_year_2019_2021,
    ROUND(avg_crisis, 1)                                     AS avg_per_year_2023_2025,
    ROUND(100.0 * (avg_crisis / avg_before - 1), 1)          AS change_pct,
    ROUND(100.0 * avg_crisis / SUM(avg_crisis) OVER (), 1)   AS share_of_sweden_pct,
    RANK() OVER (ORDER BY avg_crisis / avg_before DESC)      AS rank_by_increase
FROM periods
ORDER BY avg_crisis DESC;


-- name: Q9 Stockholm county municipalities - last 12 months vs the 12 months before
WITH bounds AS (
    SELECT MAX(month_date) AS last_month FROM fact_bankruptcies_construction_detail
),
per_municipality AS (
    SELECT
        f.region_code,
        SUM(CASE WHEN f.month_date >  date(b.last_month, '-12 months') THEN f.bankruptcies ELSE 0 END)
            AS last_12m,
        SUM(CASE WHEN f.month_date <= date(b.last_month, '-12 months')
                  AND f.month_date >  date(b.last_month, '-24 months') THEN f.bankruptcies ELSE 0 END)
            AS previous_12m
    FROM fact_bankruptcies_construction_detail AS f
    CROSS JOIN bounds AS b
    GROUP BY f.region_code
)
SELECT
    RANK() OVER (ORDER BY COALESCE(p.last_12m, 0) DESC) AS rank_last_12m,
    r.region_name                                       AS municipality,
    COALESCE(p.last_12m, 0)                             AS last_12m,
    COALESCE(p.previous_12m, 0)                         AS previous_12m,
    COALESCE(p.last_12m, 0) - COALESCE(p.previous_12m, 0) AS change
FROM dim_region AS r
LEFT JOIN per_municipality AS p ON p.region_code = r.region_code
WHERE r.region_level = 'municipality'
  AND r.county_code = '01'
ORDER BY rank_last_12m, municipality;


-- name: Q10 Who goes bankrupt? Size class and legal form per year (share of construction bankruptcies)
-- NOTE: the share of firms with no employees jumps from about 40 % to 65 % in 2021,
-- and employees per bankruptcy halves in ALL industries the same year (see Q6).
-- That looks like a change in how employees are counted rather than a real shift,
-- so compare years before and after 2021 with care.
SELECT
    CAST(strftime('%Y', month_date) AS INTEGER) AS year,
    SUM(bankruptcies) AS bankruptcies,
    ROUND(100.0 * SUM(CASE WHEN size_class_code = '00' THEN bankruptcies END) / SUM(bankruptcies), 1)
        AS no_employees_pct,
    ROUND(100.0 * SUM(CASE WHEN size_class_code IN ('01', '02-04') THEN bankruptcies END) / SUM(bankruptcies), 1)
        AS employees_1_4_pct,
    ROUND(100.0 * SUM(CASE WHEN size_class_code IN ('05-09', '10-19') THEN bankruptcies END) / SUM(bankruptcies), 1)
        AS employees_5_19_pct,
    ROUND(100.0 * SUM(CASE WHEN size_class_code IN ('20-49', '50+') THEN bankruptcies END) / SUM(bankruptcies), 1)
        AS employees_20_plus_pct,
    SUM(CASE WHEN size_class_code IN ('20-49', '50+') THEN bankruptcies ELSE 0 END)
        AS firms_20_plus_employees,
    ROUND(100.0 * SUM(CASE WHEN legal_form_code = 'a' THEN bankruptcies END) / SUM(bankruptcies), 1)
        AS limited_company_pct
FROM fact_bankruptcies_construction_detail
GROUP BY 1
ORDER BY 1;


-- name: Q11 Early warning - what happened to bankruptcies 12 months after each confidence level?
-- Each month is grouped by Konjunkturinstitutet's confidence indicator (100 = normal),
-- then we look at how rolling 12-month bankruptcies changed over the following year.
WITH base AS (
    SELECT
        month_date,
        confidence_construction,
        rolling_12m_bankruptcies,
        LEAD(rolling_12m_bankruptcies, 12) OVER (ORDER BY month_date) AS rolling_12m_one_year_later
    FROM vw_construction_monthly
),
bucketed AS (
    SELECT
        CASE
            WHEN confidence_construction <  90  THEN '1. below 90 (weak)'
            WHEN confidence_construction <  100 THEN '2. 90-100 (below normal)'
            WHEN confidence_construction <  110 THEN '3. 100-110 (above normal)'
            ELSE                                     '4. 110+ (strong)'
        END AS confidence_level,
        100.0 * (rolling_12m_one_year_later * 1.0 / rolling_12m_bankruptcies - 1) AS change_next_12m_pct
    FROM base
    WHERE confidence_construction IS NOT NULL
      AND rolling_12m_bankruptcies IS NOT NULL
      AND rolling_12m_one_year_later IS NOT NULL
)
SELECT
    confidence_level,
    COUNT(*)                                                      AS n_months,
    ROUND(AVG(change_next_12m_pct), 1)                            AS avg_change_next_12m_pct,
    ROUND(MIN(change_next_12m_pct), 1)                            AS min_change_pct,
    ROUND(MAX(change_next_12m_pct), 1)                            AS max_change_pct,
    SUM(CASE WHEN change_next_12m_pct > 0 THEN 1 ELSE 0 END)      AS months_followed_by_increase
FROM bucketed
GROUP BY confidence_level
ORDER BY confidence_level;


-- name: Q12 Latest status - key figures for the dashboard
WITH latest_month AS (
    SELECT * FROM vw_construction_monthly
    WHERE rolling_12m_bankruptcies IS NOT NULL
    ORDER BY month_date DESC LIMIT 1
),
latest_quarter AS (
    SELECT * FROM vw_housing_starts_quarterly
    WHERE rolling_4q_housing_starts IS NOT NULL
    ORDER BY quarter_date DESC LIMIT 1
),
housing_year_ago AS (
    SELECT h.rolling_4q_housing_starts
    FROM vw_housing_starts_quarterly AS h
    JOIN latest_quarter AS l ON h.quarter_date = date(l.quarter_date, '-12 months')
)
SELECT
    m.month_date                     AS latest_month,
    m.rolling_12m_bankruptcies       AS bankruptcies_last_12m,
    m.rolling_12m_yoy_pct            AS bankruptcies_change_pct,
    m.construction_share_pct         AS share_of_all_bankruptcies_pct,
    m.end_policy_rate                AS policy_rate,
    m.cost_index_yoy_pct             AS cost_index_change_pct,
    m.confidence_construction        AS business_confidence,
    q.quarter_date                   AS latest_housing_quarter,
    q.rolling_4q_housing_starts      AS housing_starts_last_4q,
    ROUND(100.0 * (q.rolling_4q_housing_starts * 1.0 / y.rolling_4q_housing_starts - 1), 1)
                                     AS housing_starts_change_pct
FROM latest_month AS m
CROSS JOIN latest_quarter AS q
CROSS JOIN housing_year_ago AS y;
