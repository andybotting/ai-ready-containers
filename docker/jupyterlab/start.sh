#!/bin/bash
# start.sh
#  Description: Starts JupyterLab with the attendee's password (JUPYTER_PASSWORD), hashed at startup so the plain password never lands in a config file.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
set -euo pipefail

HASHED_PASSWORD=$(python -c "import os; from jupyter_server.auth import passwd; print(passwd(os.environ['JUPYTER_PASSWORD']))")

exec jupyter lab \
    --ip=0.0.0.0 \
    --port=8888 \
    --no-browser \
    --ServerApp.base_url=/jupyter \
    --ServerApp.trust_xheaders=True \
    --IdentityProvider.token= \
    --PasswordIdentityProvider.hashed_password="$HASHED_PASSWORD" \
    --ServerApp.root_dir=/home/aiready/work
