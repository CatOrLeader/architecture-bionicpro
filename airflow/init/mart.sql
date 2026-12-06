CREATE TABLE IF NOT EXISTS reports.daily_usage (
    day Date,
    owner_sub String,
    device_id String,
    movements UInt64,
    avg_response_ms Float64
) ENGINE = MergeTree
PARTITION BY day
ORDER BY (owner_sub, day, device_id);
