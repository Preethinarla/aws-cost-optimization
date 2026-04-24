import pandas as pd
import random
import os
from datetime import datetime, timedelta

INSTANCES = [
    {"id": "i-001", "name": "web-server-1",  "type": "t3.2xlarge", "cpu": 8, "ram": 32, "cost_per_day": 14.4,  "tag": "over-provisioned"},
    {"id": "i-002", "name": "api-server-1",  "type": "c5.2xlarge", "cpu": 8, "ram": 16, "cost_per_day": 12.8,  "tag": "over-provisioned"},
    {"id": "i-003", "name": "db-server-1",   "type": "r5.xlarge",  "cpu": 4, "ram": 32, "cost_per_day": 18.0,  "tag": "normal"},
    {"id": "i-004", "name": "batch-job-1",   "type": "t3.xlarge",  "cpu": 4, "ram": 16, "cost_per_day": 7.2,   "tag": "normal"},
    {"id": "i-005", "name": "old-server-1",  "type": "t3.2xlarge", "cpu": 8, "ram": 32, "cost_per_day": 14.4,  "tag": "idle"},
    {"id": "i-006", "name": "test-server-1", "type": "c5.xlarge",  "cpu": 4, "ram":  8, "cost_per_day": 6.4,   "tag": "idle/stopped"},
]

def generate_metrics(days=30, seed=42):
    random.seed(seed)
    rows = []
    for inst in INSTANCES:
        for day in range(days):
            date = datetime.now() - timedelta(days=(days - day))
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
                "date":             date.strftime("%Y-%m-%d"),
                "instance_id":      inst["id"],
                "instance_name":    inst["name"],
                "instance_type":    inst["type"],
                "cpu_cores":        inst["cpu"],
                "ram_gb":           inst["ram"],
                "cpu_utilization":  cpu,
                "ram_utilization":  ram,
                "cost_per_day":     inst["cost_per_day"],
                "status":           "stopped" if inst["tag"] == "idle/stopped" else "running",
                "region":           "ap-south-1",
                "monthly_cost":     round(inst["cost_per_day"] * 30, 2),
            })

    df = pd.DataFrame(rows)
    os.makedirs("data/raw", exist_ok=True)
    df.to_csv("data/raw/aws_metrics.csv", index=False)
    print(f"Generated {len(df)} rows saved to data/raw/aws_metrics.csv")
    return df

if __name__ == "__main__":
    generate_metrics()