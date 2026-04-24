-- This runs automatically when ClickHouse starts for the first time

CREATE DATABASE IF NOT EXISTS aws_metrics;

-- Raw metrics table (30-day CloudWatch data)
CREATE TABLE IF NOT EXISTS aws_metrics.raw_metrics (
    date              Date,
    instance_id       String,
    instance_name     String,
    instance_type     String,
    cpu_cores         UInt8,
    ram_gb            UInt16,
    cpu_utilization   Float32,
    ram_utilization   Float32,
    cost_per_day      Float32,
    status            String,
    region            String,
    monthly_cost      Float32,
    inserted_at       DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (date, instance_id);

-- Recommendations table (optimization results)
CREATE TABLE IF NOT EXISTS aws_metrics.recommendations (
    instance_id       String,
    instance_name     String,
    instance_type     String,
    avg_cpu           Float32,
    avg_ram           Float32,
    monthly_cost      Float32,
    recommendation    String,
    recommended_type  String,
    savings_usd       Float32,
    optimized_cost    Float32,
    analyzed_at       DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (analyzed_at, instance_id);

-- Pipeline run logs
CREATE TABLE IF NOT EXISTS aws_metrics.pipeline_logs (
    run_id            String,
    task_name         String,
    status            String,
    rows_processed    UInt32,
    run_at            DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY run_at;