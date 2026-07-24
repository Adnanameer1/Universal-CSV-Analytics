-- Year-over-year revenue growth using a window function (LAG)
WITH yearly AS (
    SELECT
        Year,
        ROUND(SUM(Revenue), 2) AS TotalRevenue
    FROM sales
    GROUP BY Year
)
SELECT
    Year,
    TotalRevenue,
    LAG(TotalRevenue) OVER (ORDER BY Year)                                    AS PrevYearRevenue,
    ROUND(
        (TotalRevenue - LAG(TotalRevenue) OVER (ORDER BY Year)) * 100.0
        / NULLIF(LAG(TotalRevenue) OVER (ORDER BY Year), 0), 2
    )                                                                          AS YoY_Growth_Pct
FROM yearly
ORDER BY Year;
