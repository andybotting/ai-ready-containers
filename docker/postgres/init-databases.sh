#!/bin/bash
# init-databases.sh
#  Description: Creates the Airflow and MLflow databases and users, mirroring the postgres-local + per-service database setup of the ai-ready image.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
    CREATE USER airflow WITH PASSWORD '$AIRFLOW_DB_PASSWORD';
    CREATE DATABASE airflow OWNER airflow;
    CREATE USER mlflow WITH PASSWORD '$MLFLOW_DB_PASSWORD';
    CREATE DATABASE mlflow OWNER mlflow;
EOSQL
