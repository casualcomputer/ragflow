# SageMaker Studio Code Editor space

The full RAGFlow backend and the Streamlit process can use a single space. The
Studio profile in `scripts/sagemaker_backend.py` is designed for the Docker
restrictions documented by AWS; **it has not yet been deployed in an actual AWS
Code Editor space**. A local shared-network simulation and a separate authenticated
path-proxy browser test provide narrower evidence, described below.

## Prerequisites

- Enable Docker access for the domain and start a new Code Editor application as
  described in [AWS's Docker setup guide](https://docs.aws.amazon.com/sagemaker/latest/dg/studio-updated-local-get-started.html).
  Use Studio's Docker proxy, not a Docker daemon installed inside the space.
- Install the Docker CLI/Compose plugin, Git, and uv in the space. Confirm
  `docker info` and `docker compose version` work before starting the stack.
- Put this repository and its data directory on the space's persistent EBS
  filesystem. AWS allows EBS bind mounts for Code Editor; named Docker volumes and
  arbitrary host paths are unsuitable here.
- Budget for the full backend, local models, and documents. [Upstream's starting
  recommendation](https://github.com/infiniflow/ragflow/blob/bb7b3c28888c21e1610678d3d7b8c2094265a644/README.md)
  is 4 CPU cores, 16 GB RAM, and 50 GB available disk; models and
  concurrent parsing may need more. This is not a lightweight frontend-only app.
- The Docker environment must reach the configured image registries, and Ollama
  must reach its model registry. A private VPC needs appropriate network access.

## Start everything inside the space

From the repository in a Code Editor terminal:

```bash
uv sync
uv run python scripts/sagemaker_backend.py prepare
uv run python scripts/sagemaker_backend.py start
uv run ragflow-studio --server.address 127.0.0.1 --server.port 8501
```

`prepare` writes an inspectable Compose file and private infrastructure passwords
under `~/ragflow-studio-data`. Pass `--storage-dir /your/ebs/path` to every helper
command to choose a different persistent directory. `start` pulls the containers,
waits for backend health, downloads local embedding/chat models, and creates a
local test account. It can take several minutes on first use. Existing data and
credentials are reused. `--no-models` skips model downloads/configuration, so
ingestion and chat then require a separately configured provider.

The Studio profile makes these changes to the ordinary local deployment:

- Every container uses `network_mode: sagemaker`, with no port mappings, custom
  Docker networks, or named volumes. Backend services communicate at loopback.
- Data uses persistent bind mounts. Deployment configuration is mounted read-only.
- ClickHouse uses TCP 9900 to avoid conflicting with object storage on TCP 9000.
- The image's bundled nginx frontend is not started; Streamlit supplies the UI.
- Elasticsearch avoids memory-mapped storage and does not require changing the
  host's `vm.max_map_count`. Service listeners are bound to loopback.

These choices follow [AWS's Docker restrictions](https://docs.aws.amazon.com/sagemaker/latest/dg/studio-updated-local.html).
This is a manually managed application stack, not a claim that SageMaker Local
Mode supports multi-container training jobs.

In Streamlit, select **Sign in**, keep the backend URL
`http://127.0.0.1:9380`, and use the credentials in
`~/ragflow-studio-data/test-account.json`. The browser does not need access to
9380: Python makes the backend requests inside the space. The administrator API
is separate at `http://127.0.0.1:9381`.

```bash
uv run python scripts/sagemaker_backend.py status
uv run python scripts/sagemaker_backend.py stop
```

`stop` preserves all data. To inspect service logs, use the generated Compose
file with `docker compose --env-file ~/ragflow-studio-data/.env -f
~/ragflow-studio-data/compose.json logs --tail 100 ragflow-cpu`. Logs can contain
sensitive operational information; do not commit them or the generated secrets.

## Browser URL and path proxy

Only Streamlit's port 8501 needs a browser preview or tunnel. Open it through the
mechanism supplied by your Code Editor environment. Keep the backend address in
the sidebar as loopback; do not replace it with the browser's proxy URL.

AWS's published `/jupyterlab/default/proxy/8501/` Streamlit example is for
[JupyterLab](https://aws.amazon.com/blogs/machine-learning/build-streamlit-apps-in-amazon-sagemaker-studio/).
It does not establish an equivalent Code Editor URL. This project does not invent
a `/codeeditor/.../proxy/8501/` route. If your Code Editor environment has no
working preview route, AWS documents [remote Code Editor access from a local IDE](https://docs.aws.amazon.com/sagemaker/latest/dg/remote-access-local-ide-setup.html),
which can provide a port-forwarding path while all services stay in the space.

The frontend uses relative component assets, including the PDF JavaScript worker.
Original PDF bytes are fetched by authenticated Python requests and passed to the
viewer; no API token or raw backend file URL is embedded in the browser. A proxy
must forward WebSocket upgrades as well as HTTP. Do not disable CORS, XSRF, or
authentication to fix a routing problem.

For a proxy that **strips** its prefix before forwarding, run Streamlit with the
default empty `server.baseUrlPath`. For a proxy that **preserves** the prefix, set
Streamlit's `--server.baseUrlPath` to that exact prefix and have the proxy forward
it consistently. These are different arrangements; adding a prefix setting to a
stripping proxy breaks routing.

## Evidence and remaining checks

On 2026-11-26 the app was tested in a browser at
`http://127.0.0.1:18888/studio/proxy/8501/`, behind an authenticated local Jupyter
server proxy. Sign-in, dataset selection, real PDF retrieval, source download
preparation, PDF rendering, text selection layer, and passage-coordinate outlines
worked with the nested path. The viewer loaded its JavaScript and PDF worker
under that same prefix. This is a proxy compatibility test, **not** an AWS Code
Editor deployment test.

The Studio service configuration was also exercised locally by replacing only
`network_mode: sagemaker` with `network_mode: service:studio` for an isolated
network-namespace anchor. All backend services shared that namespace, used
loopback addresses and bind mounts, and published no backend ports. Two concurrent
full stacks initially exceeded the Docker VM's 8 GB memory and killed
Elasticsearch; run one stack at a time in that constrained test environment.
With the ordinary stack stopped, all five `tests/test_live_backend.py` tests
passed in 28.54 seconds: dependency/model health, workflow execution/publishing,
Streamlit dataset/chat screens, TXT ingestion/retrieval/chat/persistence, and PDF
ingestion/original download/retrieval with valid passage coordinates. The
simulation was then stopped and the ordinary demo restored. Default tests also
check the generated Studio configuration and credential reuse.

Before treating the target deployment as accepted, verify actual Code Editor
Docker permissions, persistent paths, available memory, image/model access, its
browser preview or tunnel, reconnects, and WebSocket behavior in the user's AWS
domain. No AWS domain settings, IAM policies, or cloud resources were changed here.
