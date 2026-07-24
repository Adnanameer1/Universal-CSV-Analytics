-- Category x Region combinations with the lowest profit margin
-- (helps flag underperforming segments)
SELECT
    Region,
    Category,
    ROUND(SUM(Revenue), 2)                                  AS TotalRevenue,
    ROUND(SUM(Profit), 2)                                   AS TotalProfit,
    ROUND(SUM(Profit) * 100.0 / NULLIF(SUM(Revenue), 0), 2) AS ProfitMarginPct
FROM sales
GROUP BY Region, Category
HAVING SUM(Revenue) > 0
ORDER BY ProfitMarginPct ASC
LIMIT 10;
