-- Monthly revenue, profit, and order volume trend
SELECT
    YearMonth,
    ROUND(SUM(Revenue), 2)  AS TotalRevenue,
    ROUND(SUM(Profit), 2)   AS TotalProfit,
    COUNT(DISTINCT OrderID) AS OrderCount
FROM sales
GROUP BY YearMonth
ORDER BY YearMonth;
