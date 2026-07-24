-- Top 10 highest-value customers by total revenue
SELECT
    CustomerID,
    CustomerName,
    Region,
    ROUND(SUM(Revenue), 2)  AS TotalRevenue,
    COUNT(DISTINCT OrderID) AS TotalOrders
FROM sales
GROUP BY CustomerID, CustomerName, Region
ORDER BY TotalRevenue DESC
LIMIT 10;
