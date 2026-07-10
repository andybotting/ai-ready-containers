# Dockerfile
#  Description: Apache Airflow 3.1 image for the AI Ready Workshop.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#
# Extends the official image with the workshop's base-tier ML libraries so
# DAG tasks can run the same code as the JupyterLab notebooks.
FROM apache/airflow:3.1.8

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "apache-airflow==3.1.8" -r /tmp/requirements.txt

COPY variables.json /opt/airflow/variables.json
