# Dockerfile
#  Description: nginx gateway image for the AI Ready Workshop.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt

FROM nginx:1.27-alpine

COPY conf/proxy_params /etc/nginx/proxy_params
COPY conf/aiready.inc /etc/nginx/aiready.inc
# Ships the demo credential (user "aiready" / password "aiready") so a
# fresh clone builds without any local setup. On deployed VMs the ansible
# deploy role templates a real per-attendee htpasswd over the top of
# conf/htpasswd-example before build, so this same COPY picks it up.
COPY conf/htpasswd-example /etc/nginx/htpasswd
# COPY preserves the source file's restrictive mode; the nginx workers run
# as the unprivileged nginx user and need to read it (else auth_basic 500s).
RUN chmod 644 /etc/nginx/htpasswd
COPY conf/default.conf /etc/nginx/conf.d/default.conf
COPY html /usr/share/nginx/html
