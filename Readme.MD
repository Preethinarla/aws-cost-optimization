-----AWS Cost Optimization ---------
A monolithic application that analyzes AWS EC2 infrastructure costs, identifies inefficiencies, and provides actionable recommendations to reduce monthly cloud spending. 

--Architecture 
Data Generator → Apache Airflow → ClickHouse → FastAPI → Streamlit Dashboard 

---Service URLs
Apache Airflow = http://localhost:8081   username/password  = admin / admin
ClickHouse     =http://localhost:8123/play 
FastAPI Docs   =http://127.0.0.1:8000/docs 
Dashboard      =http://localhost:8501No 

----Apache Airflow DAG
DAG ID: aws_cost_optimization
Schedule: @daily (runs every day at midnight)
Task 1: generate_metrics_data
        → Saves to data/raw/aws_metrics.csv

Task 2: run_cost_optimization
        → Reads CSV file
        → Applies TERMINATE / DOWNSIZE / KEEP rules
        → Inserts into ClickHouse

Task 3: log_to_clickhouse
        → Logs pipeline run to pipeline_logs table 

----ClickHouse Schema
Database: aws_metrics
Table 1 — raw_metrics
Stores 30 days of CPU and RAM metrics for all instances.
Table 2 — recommendations
Stores optimization recommendation per instance with savings amount.
Table 3 — pipeline_logs
Stores history of every pipeline run. 


-----API Endpoints
Base URL: http://127.0.0.1:8000
1.GET/ 
2.GET/summary    - Total cost, savings, optimized cost
3.GET/recommendations - All 6 instance recommendations
4.GET/metrics/{instance_name}   - 30-day data for one instance
5.GET/pipeline-logs  - Pipeline run history 

----Optimization Rules
1. CPU < 5% AND RAM < 15%   -  TERMINATE
2. Status = stopped         -  TERMINATE
3. CPU < 25% AND RAM < 40%DOWNSIZE50%CPU >= 25%    -  KEEP


----Right-Sizing Map
1. t3.2xlarge     -  t3.medium     - ~$216/mo
2. c5.2xlarge     -  c5.large      - ~$192/mo
3. r5.xlarge      -  r5.large      - ~$270/mo
4. t3.xlarge      -  t3.small      - ~$108/mo 

---Important Notes

--terraform.tfvars is excluded from Git — never commit AWS credentials
--.terraform/ folder is excluded — Terraform provider files are large (685 MB)
--random.seed(42) ensures reproducible data across pipeline runs
--PostgreSQL is required by Airflow internally — it does not store your data
--ClickHouse stores all project data — raw_metrics, recommendations, pipeline_logs


----Docker Services
  yamlServices running:
  postgres          → Airflow metadata database (port 5432)
  airflow-init      → One-time setup task
  airflow-webserver → Airflow UI (port 8081)
  airflow-scheduler → DAG scheduler
  clickhouse        → Analytics database (port 8123)