SELECT
    master.master_id,
    COUNT(orders.source_record) AS order_count
FROM customer_master AS master
LEFT JOIN orders_resolved AS orders
    ON orders.master_id = master.master_id
GROUP BY master.master_id
ORDER BY master.master_id;
