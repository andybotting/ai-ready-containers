# Running AI Ready on JupyterHub or BinderHub

The docker-compose stack runs nine containers behind an nginx gateway. A
JupyterHub or BinderHub user gets one container (one pod), one user and the
hub's own login. The `binder/` directory packs the same stack into that shape:
JupyterLab, MLflow and Apache Airflow in one image, built by
[repo2docker](https://repo2docker.readthedocs.io/), with the AI Ready landing
page as the start page.

The docker-compose stack is unchanged and still the way to run the workshop
on a laptop or a VM.

## How it fits into one pod

| Compose stack | Single pod (`binder/`) |
|---|---|
| nginx gateway, basic auth | [jupyter-server-proxy](https://jupyter-server-proxy.readthedocs.io/) behind the hub's login: `<prefix>/aiready/`, `<prefix>/mlflow/`, `<prefix>/airflow/` |
| Jupyter password | the hub's login |
| Postgres | SQLite files in `~/.aiready/` |
| Airflow api-server, scheduler, dag-processor, triggerer (4 containers) | `airflow standalone` (one process tree), in its own virtualenv |
| MLflow container | `mlflow server` on 127.0.0.1:5000 |
| Airflow login (SimpleAuthManager users) | no login: `simple_auth_manager_all_admins`, since only the hub-authenticated user can reach it |
| `./content` bind mount | `~/aiready/`, copied from the image on first start |

`<prefix>` is the user's server prefix, such as `/user/jane/`. MLflow and
Airflow are started before JupyterLab by `binder/start`, under `supervisord`,
so DAG runs and the notebooks' `MLFLOW_TRACKING_URI` work before anyone opens
the UIs. Their logs are in `~/.aiready/logs/`.

From the landing page, the JupyterLab, MLflow and Airflow tiles open each
application. Inside JupyterLab, the launcher has an **AI Ready** section with
tiles back to the landing page, MLflow and Airflow.

## Files

| File | Purpose |
|---|---|
| `binder/environment.yml` | Python 3.12, JupyterLab, jupyter-server-proxy, supervisor, tini and the base ML libraries (as `docker/base/requirements.txt`) |
| `binder/postBuild` | Airflow 3.1.8 virtualenv (official constraints, then `docker/airflow/requirements.txt`); copies the content and landing page into the image; writes the jupyter-server-proxy config |
| `binder/start` | repo2docker start script: sources `aiready-services`, then runs the notebook server |
| `binder/aiready-services` | sets the MLflow and Airflow environment for the user's prefix, seeds `~/aiready/`, starts `supervisord` |
| `binder/landing/` | the landing page, with links relative to `<prefix>/aiready/` |

## BinderHub

BinderHub builds the image from the repository on first launch. To open on
the landing page, add `urlpath=aiready/` to the launch link:

```
https://<binderhub>/v2/gh/<org>/ai-ready-containers/<branch>?urlpath=aiready/
```

Limits on BinderHub:

- **Nothing persists.** MLflow runs, registered models and Airflow history are
  lost when the session ends.
- Sessions are culled after a period of inactivity (10 minutes on the Nectar
  BinderHub). A running DAG does not count as activity in the browser.
- The first launch of a new commit waits for a full image build.

That suits demonstrations and short workshops, not ongoing work.

## JupyterHub

Build the image with the repository **outside** the home directory, and push
it to a registry the hub can pull from:

```bash
repo2docker --no-run --user-id 1000 --user-name jovyan \
    --target-repo-dir /srv/repo \
    --image-name <registry>/<project>/aiready:<tag> .
docker push <registry>/<project>/aiready:<tag>
```

`--target-repo-dir` matters: by default repo2docker copies the repository,
including `binder/start`, into `$HOME`. On JupyterHub the user's home volume
is mounted over `$HOME`, which hides the start script, and the server fails
to start (`FileNotFoundError: '/home/jovyan/binder/start'`).

Example z2jh profile entry that opens on the landing page:

```yaml
singleuser:
  profileList:
    - display_name: AI Ready
      slug: aiready-environment
      description: JupyterLab with MLflow and Apache Airflow, and the AI Ready workshop.
      kubespawner_override:
        image: <registry>/<project>/aiready:<tag>
        default_url: /aiready/
```

On JupyterHub, `~/aiready/` (the workshop content) and `~/.aiready/` (MLflow
and Airflow state) are on the user's home volume, so they persist between
sessions. The content is copied from the image only when `~/aiready/` does not
exist, so later image updates don't overwrite a user's changes.

## Resources

Measured with `docker stats` on a local test run of the image (18 December
2026), not yet on a hub:

| State | Memory |
|---|---|
| Idle, after start (MLflow, Airflow, JupyterLab) | about 1.3 GiB |
| After the training DAG, notebook 03 and the inference DAG | about 2.5 to 2.7 GiB |

- Services are reachable about 15 seconds after the container starts.
- The training DAG takes 25 to 40 seconds, the inference DAG about 15
  seconds.
- The image is about 1.45 GB compressed (5.8 GB unpacked). The Airflow
  virtualenv is the biggest single part.

The Nectar hubs' user pods (4 GiB guaranteed on JupyterHub and BinderHub
prod) fit this. Scikit-learn steps that use all cores (joblib) start one
worker per CPU, so memory rises with the CPU limit. Whether the BinderHub
build pod (4 GiB limit on Nectar prod) completes the build has not been
tested yet.

## Things that needed care

These were found while testing the prototype; each is handled in `binder/`.

- **jupyter-server-proxy config must be a `.py` file.** A `ServerProxy`
  section in `jupyter_server_config.d/*.json` was ignored (jupyter-server
  2.17, jupyter-server-proxy 4.6.1), and every proxied path returned a 302
  from Jupyter's trailing-slash handler.
- **Airflow's `[api] base_url` must be a path** (`<prefix>airflow`), not
  `http://127.0.0.1:8080/...`. Airflow redirects the browser to it after the
  all-admins login. `[core] execution_api_server_url` is then set explicitly
  to the internal address, since task processes call the Execution API
  directly.
- **Default worker counts are sized for servers.** With defaults the pod used
  5.2 GiB: 32 LocalExecutor workers (about 140 MB each), 4 MLflow web workers
  and 8 MLflow job consumers (about 245 MB each). `binder/aiready-services`
  sets Airflow `parallelism` to 4, one Airflow API worker, one MLflow worker,
  and turns off MLflow's job runner (`MLFLOW_SERVER_ENABLE_JOB_EXECUTION`),
  which serves GenAI features the workshop does not use.
- **Orphaned task processes.** Airflow task runners exit as orphans, which are
  reparented to PID 1, the repo2docker entrypoint, which does not reap them.
  `supervisord` runs under `tini -s` (subreaper mode), which does.
- **skops and tree models** (affects the compose stack too). MLflow saves
  scikit-learn models with skops and reloads them as a check; skops 0.16
  rejects `sklearn.tree._tree.Tree` unless trusted, so the training task
  failed after logging its run. `content/src/vep_pipeline.py` now trusts it;
  the model is the one the same run has just trained.

## How it was tested

Locally, with repo2docker builds of both layouts (`aiready-hub:binder`
with the default layout, `aiready-hub:jhub` with `--target-repo-dir
/srv/repo`). Each image was run the way the hub runs it (`jupyter lab
--ServerApp.base_url=<prefix>` with `JUPYTERHUB_SERVICE_PREFIX` set), with a
`/user/<name>/` prefix and with none. The JupyterHub layout was also run with
an empty, user-owned home volume, then restarted. The checks:

- landing page, its links, MLflow and Airflow all answer through the proxy;
- the Airflow all-admins login redirects to a browser-reachable path;
- both DAGs load without import errors, and both run to success through the
  proxied Airflow API (the training DAG logs and registers the model in
  MLflow);
- setting the `prod` alias through the proxied MLflow API (the notebook's
  manual step), then executing notebook 03, succeeds;
- the Jupyter server process carries `MLFLOW_TRACKING_URI`, so kernels do;
- after a restart on the same home volume, the workspace is not re-seeded,
  and MLflow models and Airflow run history are still there.

Not yet tested: a launch on a real BinderHub or JupyterHub, and clicking
through the UIs in a browser (the checks above use HTTP requests).

## Not covered

- GPU tiers (PyTorch, TensorFlow, LLM libraries).
- More than one user sharing an MLflow server or Airflow instance: each user
  has their own.
