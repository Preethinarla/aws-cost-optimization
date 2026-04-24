from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime
import sys
import os

sys.path.insert(0, "/opt/airflow/src")


def task_generate_data():
    import pandas as pd
    import random
    from datetime import datetime as dt
    from datetime import timedelta

    INSTANCES = [
        {"id": "i-001", "name": "web-server-1",  "type": "t3.2xlarge", "cpu": 8, "ram": 32, "cost_per_day": 14.4,  "tag": "over-provisioned"},
        {"id": "i-002", "name": "api-server-1",  "type": "c5.2xlarge", "cpu": 8, "ram": 16, "cost_per_day": 12.8,  "tag": "over-provisioned"},
        {"id": "i-003", "name": "db-server-1",   "type": "r5.xlarge",  "cpu": 4, "ram": 32, "cost_per_day": 18.0,  "tag": "normal"},
        {"id": "i-004", "name": "batch-job-1",   "type": "t3.xlarge",  "cpu": 4, "ram": 16, "cost_per_day": 7.2,   "tag": "normal"},
        {"id": "i-005", "name": "old-server-1",  "type": "t3.2xlarge", "cpu": 8, "ram": 32, "cost_per_day": 14.4,  "tag": "idle"},
        {"id": "i-006", "name": "test-server-1", "type": "c5.xlarge",  "cpu": 4, "ram":  8, "cost_per_day": 6.4,   "tag": "idle/stopped"},
    ]

    random.seed(42)
    rows = []
    for inst in INSTANCES:
        for day in range(30):
            date = dt.now() - timedelta(days=(30 - day))
            if inst["tag"] == "over-provisioned":
                cpu = round(random.uniform(5, 22), 2)
                ram = round(random.uniform(10, 35), 2)
            elif inst["tag"] == "idle":
                cpu = round(random.uniform(0, 4), 2)
                ram = round(random.uniform(2, 10), 2)
            elif inst["tag"] == "idle/stopped":
                cpu = 0.0
                ram = 0.0
            else:
                cpu = round(random.uniform(45, 80), 2)
                ram = round(random.uniform(55, 85), 2)

            rows.append({
                "date":            date.strftime("%Y-%m-%d"),
                "instance_id":     str(inst["id"]),
                "instance_name":   str(inst["name"]),
                "instance_type":   str(inst["type"]),
                "cpu_cores":       int(inst["cpu"]),
                "ram_gb":          int(inst["ram"]),
                "cpu_utilization": float(cpu),
                "ram_utilization": float(ram),
                "cost_per_day":    float(inst["cost_per_day"]),
                "status":          "stopped" if inst["tag"] == "idle/stopped" else "running",
                "region":          "ap-south-1",
                "monthly_cost":    float(round(inst["cost_per_day"] * 30, 2)),
            })

    df = pd.DataFrame(rows)

    # Force correct types
    df["date"]            = pd.to_datetime(df["date"]).dt.date
    df["instance_id"]     = df["instance_id"].astype(str)
    df["instance_name"]   = df["instance_name"].astype(str)
    df["instance_type"]   = df["instance_type"].astype(str)
    df["cpu_cores"]       = df["cpu_cores"].astype("int32")
    df["ram_gb"]          = df["ram_gb"].astype("int32")
    df["cpu_utilization"] = df["cpu_utilization"].astype("float32")
    df["ram_utilization"] = df["ram_utilization"].astype("float32")
    df["cost_per_day"]    = df["cost_per_day"].astype("float32")
    df["status"]          = df["status"].astype(str)
    df["region"]          = df["region"].astype(str)
    df["monthly_cost"]    = df["monthly_cost"].astype("float32")

    os.makedirs("/opt/airflow/data/raw", exist_ok=True)
    df.to_csv("/opt/airflow/data/raw/aws_metrics.csv", index=False)
    print("Generated " + str(len(df)) + " rows")


def task_run_pipeline():
    import pandas as pd
    import clickhouse_connect
    from datetime import datetime as dt

    client = clickhouse_connect.get_client(
        host="clickhouse",
        port=8123,
        username="default",
        password="",
        database="aws_metrics"
    )

    # Load CSV with correct types
    df = pd.read_csv("/opt/airflow/data/raw/aws_metrics.csv")
    df["date"]            = pd.to_datetime(df["date"]).dt.date
    df["instance_id"]     = df["instance_id"].astype(str)
    df["instance_name"]   = df["instance_name"].astype(str)
    df["instance_type"]   = df["instance_type"].astype(str)
    df["cpu_cores"]       = df["cpu_cores"].astype("int32")
    df["ram_gb"]          = df["ram_gb"].astype("int32")
    df["cpu_utilization"] = df["cpu_utilization"].astype("float32")
    df["ram_utilization"] = df["ram_utilization"].astype("float32")
    df["cost_per_day"]    = df["cost_per_day"].astype("float32")
    df["status"]          = df["status"].astype(str)
    df["region"]          = df["region"].astype(str)
    df["monthly_cost"]    = df["monthly_cost"].astype("float32")

    print("Loaded " + str(len(df)) + " rows")

    # Insert raw metrics into ClickHouse
    client.insert_df("raw_metrics", df)
    print("Inserted into ClickHouse: raw_metrics")

    # Aggregate per instance
    summary = df.groupby(
        ["instance_id", "instance_name", "instance_type", "status"]
    ).agg(
        avg_cpu=("cpu_utilization", "mean"),
        avg_ram=("ram_utilization", "mean"),
        monthly_cost=("monthly_cost", "first"),
    ).reset_index()

    DOWNSIZE_MAP = {
        "t3.2xlarge": "t3.medium",
        "c5.2xlarge": "c5.large",
        "r5.xlarge":  "r5.large",
        "t3.xlarge":  "t3.small",
        "c5.xlarge":  "c5.large",
    }

    results = []
    for i in range(len(summary)):
        row      = summary.iloc[i]
        avg_cpu  = float(row["avg_cpu"])
        avg_ram  = float(row["avg_ram"])
        status   = str(row["status"])
        cost     = float(row["monthly_cost"])
        inst_type = str(row["instance_type"])

        if status == "stopped" or (avg_cpu < 5 and avg_ram < 15):
            rec     = "TERMINATE"
            savings = round(cost, 2)
        elif avg_cpu < 25 and avg_ram < 40:
            rec     = "DOWNSIZE"
            savings = round(cost * 0.5, 2)
        else:
            rec     = "KEEP"
            savings = 0.0

        new_type = DOWNSIZE_MAP.get(inst_type, inst_type) if rec == "DOWNSIZE" else inst_type

        results.append({
            "instance_id":      str(row["instance_id"]),
            "instance_name":    str(row["instance_name"]),
            "instance_type":    inst_type,
            "avg_cpu":          float(avg_cpu),
            "avg_ram":          float(avg_ram),
            "monthly_cost":     float(cost),
            "recommendation":   str(rec),
            "recommended_type": str(new_type),
            "savings_usd":      float(savings),
            "optimized_cost":   float(round(cost - savings, 2)),
            "analyzed_at":      dt.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    # Build recommendations dataframe with exact types
    recs_df = pd.DataFrame(results)
    recs_df["instance_id"]      = recs_df["instance_id"].astype(str)
    recs_df["instance_name"]    = recs_df["instance_name"].astype(str)
    recs_df["instance_type"]    = recs_df["instance_type"].astype(str)
    recs_df["avg_cpu"]          = recs_df["avg_cpu"].astype("float32")
    recs_df["avg_ram"]          = recs_df["avg_ram"].astype("float32")
    recs_df["monthly_cost"]     = recs_df["monthly_cost"].astype("float32")
    recs_df["recommendation"]   = recs_df["recommendation"].astype(str)
    recs_df["recommended_type"] = recs_df["recommended_type"].astype(str)
    recs_df["savings_usd"]      = recs_df["savings_usd"].astype("float32")
    recs_df["optimized_cost"]   = recs_df["optimized_cost"].astype("float32")
    recs_df["analyzed_at"]      = pd.to_datetime(recs_df["analyzed_at"])

    client.insert_df("recommendations", recs_df)
    print("Inserted into ClickHouse: recommendations")

    total   = sum(r["monthly_cost"] for r in results)
    savings = sum(r["savings_usd"] for r in results)
    print("Current cost  : $" + str(round(total, 2)))
    print("Savings       : $" + str(round(savings, 2)))
    print("Optimized cost: $" + str(round(total - savings, 2)))


def task_log_completion():
    import clickhouse_connect
    import uuid
    from datetime import datetime as dt

    client = clickhouse_connect.get_client(
        host="clickhouse",
        port=8123,
        username="default",
        password="",
        database="aws_metrics"
    )
    run_id   = str(uuid.uuid4())
    run_time = dt.now().strftime("%Y-%m-%d %H:%M:%S")
    client.command(
        "INSERT INTO pipeline_logs VALUES "
        "('" + run_id + "', 'full_pipeline', 'SUCCESS', 180, '" + run_time + "')"
    )
    print("Pipeline run logged to ClickHouse")


with DAG(
    dag_id="aws_cost_optimization",
    start_date=datetime(2024, 1, 1),
    schedule_interval="@daily",
    catchup=False,
    tags=["aws", "cost", "optimization"],
) as dag:

    t1 = PythonOperator(
        task_id="generate_metrics_data",
        python_callable=task_generate_data
    )

    t2 = PythonOperator(
        task_id="run_cost_optimization",
        python_callable=task_run_pipeline
    )

    t3 = PythonOperator(
        task_id="log_to_clickhouse",
        python_callable=task_log_completion
    )

    t1 >> t2 >> t3