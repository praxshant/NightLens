-- Q11. Raw created_at values ending in Z, interpreted as UTC and converted to IST.
SELECT CAST(value AS INTEGER) AS utc_stamped_raw_rows
FROM data_audit
WHERE metric = 'utc_stamped_raw_rows';
