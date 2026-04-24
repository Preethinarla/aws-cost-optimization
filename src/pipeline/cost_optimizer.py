import pandas as pd
import clickhouse_connect
import uuid
from datetime import datetime

CLICKHOUSE_HOST = "localhost"
CLICKHOUSE_PORT = 8123

def get_client():
    return clickhouse_connect.get_client(
        host=CLICKHOUSE_HOST,
        port=CLICKHOUSE_PORT,
        database="aws_metrics"
    )

def get_recommendation(avg_cpu, avg_ram, status):
    if status == "stopped":
        return "TERMINATE", 100.0
    if avg_cpu < 5 and avg_ram < 15:
        return "TERMINATE", 100.0
    if avg_cpu < 25 and avg_ram < 40:
        return "DOWNSIZE", 50.0
    return "KEEP", 0.0

DOWNSIZE_MAP = {
    "t3.2xlarge": "t3.medium",
    "c5.2xlarge": "c5.large",
    "r5.xlarge":  "r5.large",
    "t3.xlarge":  "t3.small",
    "c5.xlarge":  "c5.large",
}

def run_pipeline():
    print("\n Running pipeline...")
    client = get_client()
    run_id = str(uuid.uuid4())[:8]

    # Step 1 — Load CSV
    df = pd.read_csv("data/raw/aws_metrics.csv")
    print(f"   Loaded {len(df)} rows")

    # Step 2 — Insert raw metrics into ClickHouse
    client.insert_df("raw_metrics", df)
    print(f" Inserted into ClickHouse: raw_metrics")

    # Step 3 — Aggregate
    summary = df.groupby(
        ["instance_id", "instance_name", "instance_type", "status"]
    ).agg(
        avg_cpu      = ("cpu_utilization",  "mean"),
        avg_ram      = ("ram_utilization",  "mean"),
        monthly_cost = ("monthly_cost",     "first"),
    ).reset_index()

    # Step 4 — Apply recommendations
    results = []
    for _, row in summary.iterrows():
        rec, pct = get_recommendation(row["avg_cpu"], row["avg_ram"], row["status"])
        savings   = round(row["monthly_cost"] * pct / 100, 2)
        results.append({
            "instance_id":      row["instance_id"],
            "instance_name":    row["instance_name"],
            "instance_type":    row["instance_type"],
            "avg_cpu":          round(row["avg_cpu"], 2),
            "avg_ram":          round(row["avg_ram"], 2),
            "monthly_cost":     row["monthly_cost"],
            "recommendation":   rec,
            "recommended_type": DOWNSIZE_MAP.get(row["instance_type"], row["instance_type"]) if rec == "DOWNSIZE" else row["instance_type"],
            "savings_usd":      savings,
            "optimized_cost":   round(row["monthly_cost"] - savings, 2),
            "analyzed_at":      datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })

    recs_df = pd.DataFrame(results)

    # Step 5 — Insert recommendations into ClickHouse
    client.insert_df("recommendations", recs_df)
    print(f" Inserted into ClickHouse: recommendations")

    # Step 6 — Log pipeline run
    total      = recs_df["monthly_cost"].sum()
    savings    = recs_df["savings_usd"].sum()

    print(f"\n{'─'*50}")
    print(f"  Current cost  : ${total:,.2f}")
    print(f"  Savings       : ${savings:,.2f}")
    print(f"  Optimized cost: ${total - savings:,.2f}")
    print(f"  Savings %     : {(savings/total)*100:.1f}%")
    print(f"{'─'*50}")

    return recs_df

if __name__ == "__main__":
    run_pipeline()