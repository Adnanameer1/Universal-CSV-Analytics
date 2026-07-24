-- Top 10 products by total revenue
SELECT
    ProductName,
    Category,
    ROUND(SUM(Revenue), 2) AS TotalRevenue,
    SUM(Quantity)          AS UnitsSold
FROM sales
GROUP BY ProductName, Category
ORDER BY TotalRevenue DESC
LIMIT 10;
