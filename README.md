# AI Ready Docker Stack

A Dockerised version of the [ARDC Nectar AI Ready application](https://support.ehelp.edu.au/support/solutions/articles/6000279725)
base stack: nginx landing page (basic auth), JupyterLab, Apache Airflow 3.1
and MLflow behind one gateway, with a shared Postgres.

This repository was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains. 

## Recognition
The notebooks and DAGs used as examples in this repository have been developed from the code and data from:

UshEffect-3D: Structure-informed Classification of USH2A Missense Variants for Inherited Retinal Disease
Diya Choudhary, Stephanie Portelli, David B. Ascher
bioRxiv 2026.04.23.720479; doi: https://doi.org/10.64898/2026.04.23.720479

## Architecture

```
Browser ──> nginx (:80) ── landing page (/)
              │  └── basic auth on the whole site (htpasswd)
              ├── /jupyter/  ──> JupyterLab
              ├── /airflow/  ──> Apache Airflow 3.1 (api-server, scheduler,
              │                  dag-processor, triggerer; LocalExecutor)
              └── /mlflow/   ──> MLflow tracking server + model registry
                                    │
                              Postgres (airflow + mlflow databases)
```

- **One username and password** across nginx, JupyterLab and Airflow
  (defaults `aiready` / `aiready`; override with `WORKSHOP_USERNAME` /
  `WORKSHOP_PASSWORD` env vars).
- **Tiered images:** `docker/base` is the base Python tier (Pandas, NumPy,
  Scikit-learn, Matplotlib, Seaborn, SHAP, MLflow client). JupyterLab and
  MLflow extend it; Airflow extends `apache/airflow:3.1.8` with the same
  libraries.
- **Content lives in `./content`** and is bind-mounted into JupyterLab
  and Airflow, so edits persist across restarts.

## Run it locally

Install Docker Desktop (macOS / Windows) or `docker` + the `docker compose`
plugin (Linux), then from a fresh clone:

```bash
git clone https://github.com/intersect3ai/ai-ready-containers
cd ai-ready-containers
docker build -t aiready-base:latest docker/base   # base image, one-off
docker compose up -d --build
```

Open **http://localhost** and log in with `aiready` / `aiready`.

First build takes several minutes (Python packages, JupyterLab, Airflow).
Subsequent starts are instant.

To stop:
```bash
docker compose down          # keep data
docker compose down -v       # wipe volumes (postgres, mlflow, airflow logs)
```

Postgres, MLflow artefacts and Airflow logs live in named Docker volumes,
so they survive laptop restarts and `down` (without `-v`).

## Overriding credentials

Copy `.env.example` to `.env` and change any of the variables you want to
override before running `docker compose up -d`. All variables have inline
`${VAR:-default}` fallbacks in `docker-compose.yml`, so a `.env` file is
optional.

## Run on BinderHub or JupyterHub

`binder/` packs JupyterLab, MLflow and Airflow into a single image for one
JupyterHub or BinderHub user, built with repo2docker, opening on the same
landing page. See [docs/jupyterhub-binderhub.md](docs/jupyterhub-binderhub.md)
for how it works, launch links, the JupyterHub build and its limits.

## Repository layout

```
docker/                image definitions (base, nginx, jupyterlab, mlflow, airflow)
binder/                single-image variant for BinderHub and JupyterHub (repo2docker)
content/               notebooks, DAGs, shared pipeline code and datasets
docs/                  further documentation
docker-compose.yml     the workshop stack
.env.example           template for overriding credentials
```

## Provenance

Service composition, landing page and security/user-provisioning baseline
adapted from the NeCTAR-RC image configuration scripts (`nectar-images`,
ai-ready playbook).


