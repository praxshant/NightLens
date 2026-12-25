-- Q10. Source-mirror duplicate order events removed by the cleaning pipeline.
SELECT CAST(value AS INTEGER) AS duplicate_event_rows_removed
FROM data_audit
WHERE metric = 'duplicate_event_rows_removed';
