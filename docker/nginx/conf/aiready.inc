# aiready.inc
#  Description: Shared server body for the AI Ready Workshop gateway, included by the plain-HTTP default.conf and by the TLS vhost templated by ansible.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt

root /usr/share/nginx/html;
index index.html;

# One basic-auth gate for the whole site (landing page, JupyterLab, Airflow,
# MLflow). Same username/password as the applications' own logins.
auth_basic "AI Ready Workshop";
auth_basic_user_file /etc/nginx/htpasswd;

# Landing page.
location / {
    try_files $uri $uri/ =404;
}

location /jupyter/ {
    proxy_pass http://jupyterlab:8888;
    include proxy_params;
    proxy_redirect off;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_buffering off;
    proxy_read_timeout 86400;
    proxy_send_timeout 86400;
}

location /airflow/ {
    proxy_pass http://airflow-apiserver:8080;
    include proxy_params;
    proxy_redirect off;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}

location /mlflow/ {
    proxy_pass http://mlflow:5000;
    include proxy_params;
    proxy_redirect off;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
