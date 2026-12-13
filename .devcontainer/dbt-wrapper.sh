#!/bin/sh
# dbt for the workbench. The DuckDB dev target reads gs:// with a bearer token from GCS_TOKEN
# (transformations/macros/gcs_secret.sql). Mint a fresh one from the gcloud login on every call, so an
# expired token never sticks around. Not logged in: GCS_TOKEN stays as it is.
# Log in once (persists in the gcloud volume): gcloud auth application-default login --no-launch-browser
if t=$(gcloud auth application-default print-access-token 2>/dev/null); then
  export GCS_TOKEN="$t"
fi
exec /opt/dbt/bin/dbt "$@"
