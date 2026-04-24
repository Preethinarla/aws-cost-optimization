from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import clickhouse_connect

app = FastAPI(title="AWS Cost Optimizer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_client():
    return clickhouse_connect.get_client(
        host="localhost",
        port=8123,
        username="default",
        password="",
        database="aws_metrics"
    )

@app.get("/")
def root():
    return {"message": "AWS Cost Optimizer API is running"}

@app.get("/summary")
def get_summary():
    client = get_client()
    result = client.query("SELECT sum(monthly_cost), sum(savings_usd), sum(optimized_cost) FROM recommendations")
    row = result.result_rows[0]
    return {
        "current_monthly_cost":   round(row[0], 2),
        "total_savings":          round(row[1], 2),
        "optimized_monthly_cost": round(row[2], 2),
        "savings_percentage":     round((row[1] / row[0]) * 100, 1)
    }

@app.get("/recommendations")
def get_recommendations():
    client = get_client()
    result = client.query("SELECT instance_name, instance_type, avg_cpu, avg_ram, monthly_cost, recommendation, recommended_type, savings_usd, optimized_cost FROM recommendations ORDER BY savings_usd DESC")
    columns = ["instance_name", "instance_type", "avg_cpu", "avg_ram", "monthly_cost", "recommendation", "recommended_type", "savings_usd", "optimized_cost"]
    rows = []
    for row in result.result_rows:
        rows.append(dict(zip(columns, row)))
    return {"count": len(rows), "data": rows}

@app.get("/metrics/{instance_name}")
def get_metrics(instance_name: str):
    client = get_client()
    result = client.query(
        "SELECT date, cpu_utilization, ram_utilization, cost_per_day FROM raw_metrics WHERE instance_name='" + instance_name + "' ORDER BY date"
    )
    columns = ["date", "cpu_utilization", "ram_utilization", "cost_per_day"]
    rows = []
    for row in result.result_rows:
        r = dict(zip(columns, row))
        r["date"] = str(r["date"])
        rows.append(r)
    return {"instance": instance_name, "days": len(rows), "data": rows}

@app.get("/pipeline-logs")
def get_pipeline_logs():
    client = get_client()
    result = client.query("SELECT run_id, task_name, status, rows_processed, run_at FROM pipeline_logs ORDER BY run_at DESC")
    columns = ["run_id", "task_name", "status", "rows_processed", "run_at"]
    rows = []
    for row in result.result_rows:
        r = dict(zip(columns, row))
        r["run_at"] = str(r["run_at"])
        rows.append(r)
    return {"count": len(rows), "data": rows}