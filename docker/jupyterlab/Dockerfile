# Dockerfile
#  Description: JupyterLab image on top of the workshop base tier.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#
# Jupyter's own password login is used (JUPYTER_PASSWORD env, hashed by
# start.sh), the same credentials as the nginx basic-auth gate.
FROM aiready-base:latest

RUN pip install "jupyterlab>=4.2,<5"

RUN useradd --create-home --shell /bin/bash aiready
COPY start.sh /usr/local/bin/start-jupyterlab
RUN chmod +x /usr/local/bin/start-jupyterlab

USER aiready
WORKDIR /home/aiready/work

EXPOSE 8888

CMD ["start-jupyterlab"]
