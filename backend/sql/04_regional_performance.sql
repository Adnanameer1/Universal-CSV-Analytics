-- Regional performance: revenue, profit, and margin by region
SELECT
    Region,
    ROUND(SUM(Revenue), 2)                              AS TotalRevenue,
    ROUND(SUM(Profit), 2)                                AS TotalProfit,
    ROUND(SUM(Profit) * 100.0 / NULLIF(SUM(Revenue), 0), 2) AS ProfitMarginPct,
    COUNT(DISTINCT OrderID)                              AS OrderCount
FROM sales
GROUP BY Region
ORDER BY TotalRevenue DESC;
