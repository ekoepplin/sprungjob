FROM python:3.12-slim
RUN pip install --no-cache-dir dbt==2.0.19 dbc==0.3.1 && dbc install "duckdb=2.0.1"
WORKDIR /work
