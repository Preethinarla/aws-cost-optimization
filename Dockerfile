FROM apache/airflow:2.8.1

RUN pip install --no-cache-dir \
    "clickhouse-connect==0.6.8" \
    "pandas==1.5.3"