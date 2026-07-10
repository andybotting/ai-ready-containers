# Dockerfile
#  Description: MLflow tracking server image on top of the workshop base tier.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#
# Mirrors the aiready-mlflow role (Postgres backend store, filesystem artifact
# root); served under /mlflow behind the basic-auth-protected nginx gateway.
FROM aiready-base:latest

RUN useradd --create-home --shell /bin/bash aiready \
    && mkdir -p /mlflow/artifacts \
    && chown -R aiready:aiready /mlflow
USER aiready

EXPOSE 5000

CMD ["sh", "-c", "mlflow server \
     --host 0.0.0.0 \
     --port 5000 \
     --backend-store-uri \"$MLFLOW_BACKEND_STORE_URI\" \
     --artifacts-destination /mlflow/artifacts \
     --static-prefix /mlflow"]
