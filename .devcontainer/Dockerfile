# sprungjob workbench = agentic-toolbox base + what transformations/ needs inside the container:
# gcloud (login + tokens for the DuckDB dev target) and dbt v2 with the DuckDB driver.
# compose.yaml builds this; the base image itself stays shared and untouched.
FROM agentic-toolbox-base:latest

USER root

# gcloud CLI from Google's apt repo (Debian, arm64 + amd64).
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg \
    | gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg \
 && echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
    > /etc/apt/sources.list.d/google-cloud-sdk.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends google-cloud-cli \
 && rm -rf /var/lib/apt/lists/*

# dbt v2 in /opt/dbt, outside the bind-mounted repo (the Mac's .venv/ there links to a macOS Python).
# Same pins as transformations/Dockerfile. The DuckDB driver must be at system (or user) level: dbt
# ignores a venv-level dbc driver and silently downloads its own DuckDB 1.5.4, which can't read files
# written by 2.0.1 ("version number 999") and fails the presence_intervals unit test.
ARG DBT_VERSION=2.0.19
ARG DBC_VERSION=0.3.1
ARG DUCKDB_DRIVER=2.0.1
ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python
RUN uv venv /opt/dbt --python 3.12 \
 && uv pip install --python /opt/dbt "dbt==${DBT_VERSION}" "dbc==${DBC_VERSION}" \
 && /opt/dbt/bin/dbc install --level system "duckdb=${DUCKDB_DRIVER}" \
 && chmod -R a+rX /opt/dbt /opt/uv-python

# `dbt` on PATH: mints a fresh GCS_TOKEN from the gcloud login on every call (tokens last ~1 h).
COPY dbt-wrapper.sh /usr/local/bin/dbt
RUN chmod 755 /usr/local/bin/dbt

# Mount point for the persistent gcloud login (named volume in compose.yaml).
RUN mkdir -p /home/node/.config/gcloud && chown -R node:node /home/node/.config

USER node
