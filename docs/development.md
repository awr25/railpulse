# RailPulse Development Guide

## 1. Overview

This guide describes the local development workflow, application configuration, testing procedures and operational considerations for RailPulse.

For further information about the system design and analytical methodology, see:

- [Project overview](../README.md)
- [System architecture](architecture.md)
- [Historical analytical methodology](historical_analytics.md)
- [dbt analytical warehouse](../analytics/README.md)
- [Frontend development](../frontend/README.md)
- [Data sources, licensing and publication policy](data_sources_and_licensing.md)
- [Scientific research roadmap](research_roadmap.md)

## 2. Development environment

RailPulse is primarily developed on Ubuntu 24.04 Linux.

The following environment has been validated:

| Component | Version |
|---|---|
| Python | 3.14.4 |
| Git | 2.53.0 |
| Gitleaks | 8.30.1 |
| Node.js | 22.22.1 |
| npm | 9.2.0 |
| dbt Core | 1.12.7 |
| dbt DuckDB adapter | 1.11.1 |
| DuckDB | 2.0.1 |
| Vite | 8.3.8 |

Other operating systems and dependency versions may work but have not been systematically validated.

### 2.1 Python environments

Two separate Python virtual environments are maintained.

| Environment | Purpose | Dependency file |
|---|---|---|
| `rpvenv` | Application, data collection, machine learning, API and Python tests | `requirements.txt` |
| `.dbtvenv` | Analytical transformations, dbt tests and documentation | `requirements-analytics.txt` |

Separating these environments reduces dependency conflicts between the application and analytical tooling.

Create the application environment from the repository root:

```bash
python3.14 -m venv rpvenv

source rpvenv/bin/activate

python -m pip install -r requirements.txt

python -m pip check
```

Create the analytical environment:

```bash
deactivate

python3.14 -m venv .dbtvenv

source .dbtvenv/bin/activate

python -m pip install -r requirements-analytics.txt

python -m pip check
```

To switch between existing environments:

```bash
deactivate
source rpvenv/bin/activate
```

Or:

```bash
deactivate
source .dbtvenv/bin/activate
```

Both environments include DuckDB, but only `.dbtvenv` includes dbt.

### 2.2 Python package imports

The Python application uses a `src` directory layout.

When executing application modules or tests from the repository root, set:

```bash
export PYTHONPATH=src
```

Alternatively, specify the variable for an individual command:

```bash
RAILPULSE_ENABLE_LIVE=false PYTHONPATH=src python -m pytest tests/
```

### 2.3 Publication safeguard dependencies

The local publication hooks require Git, Python 3 and Gitleaks on `PATH`.
They use only the Python standard library and do not require either virtual
environment to be active. Gitleaks 8.30.1 has been validated locally.
Install Gitleaks from a trusted distribution and verify the installation:

```bash
git --version
python3 --version
gitleaks version
```

See section 8 for hook activation and publication policy.

## 3. Application configuration

### 3.1 Environment file

An example configuration is provided in `.env.example`.

For a new installation:

```bash
cp .env.example .env
```

Edit `.env` to provide the appropriate local paths and any required external service credentials.

Do not overwrite an existing working configuration.

The populated `.env` file must not be committed to version control.

To explicitly load a trusted, shell-compatible environment file into the current terminal:

```bash
set -a
source .env
set +a
```

This exports the configuration variables so that Python, dbt and other processes launched from that terminal can access them.

Repeat this procedure when opening a new terminal or after changing the configuration.

Switching Python virtual environments within the same terminal normally preserves the exported configuration.

### 3.2 Environment variables

| Variable | Purpose |
|---|---|
| `RAILPULSE_ENABLE_LIVE` | Controls whether the integrated API starts the live consumer |
| `RAILPULSE_ROOT` | Data root used by dbt to locate source Parquet files; may be outside the repository |
| `RAILPULSE_ANALYTICS_DB` | Analytical DuckDB database path |
| `RAILPULSE_MODEL_FILE` | Optional model path override for the standalone prediction API |
| `RDM_HSP_API_KEY` | Historical Service Performance API authentication |
| `RDM_DARWIN_USERNAME` | Darwin Kafka authentication username |
| `RDM_DARWIN_PASSWORD` | Darwin Kafka authentication password |
| `RDM_DARWIN_CONSUMER_GROUP` | Darwin Kafka consumer group identifier |

The integrated application enables live predictions by default unless `RAILPULSE_ENABLE_LIVE` is explicitly disabled.

The example environment configuration disables live predictions to simplify initial historical analytics development.

The standalone prediction API and integrated live API have separate model configuration mechanisms. `RAILPULSE_MODEL_FILE` applies to the standalone prediction API.

### 3.3 Local data and artefacts

| Location | Purpose |
|---|---|
| `data/processed/hsp/` | Historical Parquet source observations |
| `data/analytics/railpulse.duckdb` | Default analytical warehouse |
| `data/processed/railpulse_live.sqlite3` | Operational prediction and outcome storage |
| `models/` | Trained machine learning artefacts |
| `analytics/target/` | Generated dbt artefacts and documentation |
| `frontend/dist/` | Compiled frontend application |

The analytical warehouse and trained model artefacts are derived outputs rather than primary source code. Local `data/` and `models/` directories are excluded from the current version-controlled source tree. A fresh checkout does not include licensed observations, trained models or operational databases. Synthetic fixtures can be generated independently. See the [publication policy](data_sources_and_licensing.md).

## 4. Running the application

### 4.1 Historical-only mode

Historical-only mode is useful when developing the analytical dashboard without live Darwin credentials or a running Kafka consumer.

The analytical warehouse must first be built from compatible licensed or independently generated synthetic source data. For synthetic operation, follow section 4.6 below.

Activate the application environment:

```bash
source rpvenv/bin/activate
```

Load the local configuration if required:

```bash
set -a
source .env
set +a
```

Start the integrated API with live predictions explicitly disabled:

```bash
RAILPULSE_ENABLE_LIVE=false \
PYTHONPATH=src \
python -m uvicorn railpulse.api.live_app:app \
    --host 127.0.0.1 \
    --port 8001
```

The historical API remains available.

The live dashboard may display no active services because the live consumer is intentionally disabled.

### 4.2 Full live prediction mode

Full live operation requires:

- Valid Darwin Kafka credentials.
- A configured consumer group.
- The trained model artefacts expected by the live service.
- Network access to the external Darwin data service.

Activate the application environment and load the configuration.

Start the integrated API:

```bash
RAILPULSE_ENABLE_LIVE=true \
PYTHONPATH=src \
python -m uvicorn railpulse.api.live_app:app \
    --host 127.0.0.1 \
    --port 8001
```

The application starts its background live consumer during the FastAPI lifespan startup.

Stopping the application with `Ctrl+C` initiates the corresponding shutdown procedure.

Use a single API worker for the current integrated live application. Multiple workers would independently instantiate live consumers and prediction state.

### 4.3 Start the frontend

Open a separate terminal:

```bash
cd frontend

npm ci

npm run dev
```

The frontend is available at:

```text
http://localhost:5174
```

The Vite development server proxies requests beginning with `/api` to the FastAPI backend on port 8001.

The frontend and backend can therefore be developed independently while maintaining a common browser-facing API origin.

### 4.4 Access from another device

The Vite development server binds to `0.0.0.0`, allowing access from other devices on the local network, subject to firewall configuration.

Find the development machine's network address:

```bash
hostname -I
```

On another device connected to the same network, open:

```text
http://<development-machine-ip>:5174
```

The backend can remain bound to `127.0.0.1` because the Vite server forwards API requests locally.

This arrangement is intended for trusted local development networks, not public internet deployment.

### 4.5 API documentation and diagnostics

FastAPI provides interactive API documentation at:

```text
http://localhost:8001/docs
```

Useful diagnostic requests include:

```bash
curl -s http://localhost:8001/health
```

```bash
curl -s \
    http://localhost:8001/historical/corridors
```

```bash
curl -s \
    'http://localhost:8001/historical/performance?corridor_code=cbg_kgx'
```

```bash
curl -s \
    'http://localhost:8001/services?limit=10&status=active'
```

A non-running live consumer is expected in historical-only mode and does not necessarily indicate an application failure.

### 4.6 Credential-free synthetic dashboard

From the repository root, create both Python environments as described in section 2.1. In the analytical environment, follow [section 6.7 of the warehouse guide](../analytics/README.md#67-build-and-test-using-synthetic-data) through the synthetic build and integration tests. Do not restore the licensed-data environment variables yet.

In the same terminal, switch to the application environment while preserving the synthetic database path:

```bash
deactivate
source rpvenv/bin/activate
printf 'Selected database: %s\n' "$RAILPULSE_ANALYTICS_DB"
test -f "$RAILPULSE_ANALYTICS_DB"
```

Verify that the printed path is the synthetic `test.duckdb` and that the file exists before continuing. Do not reload a licensed-data `.env` file.

```bash
RAILPULSE_ENABLE_LIVE=false PYTHONPATH=src \
python -m uvicorn railpulse.api.live_app:app \
    --host 127.0.0.1 --port 8001
```

In another terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5174` and select Historical analysis. The historical dashboard queries the synthetic warehouse; live predictions are disabled. No railway credentials or trained model artefacts are required for this historical workflow.

The current application initially selects the live dashboard and its footer is configured for licensed data. Automatic data-mode detection, synthetic labelling and capability-aware navigation remain planned work. Treat this as a local development demonstration, not a public-ready synthetic deployment.

Stop both servers with `Ctrl+C` when finished. Restore the licensed-data environment only if needed for authorised local work.

## 5. Analytical warehouse development

The analytical warehouse is built separately from the application.

Stop the running API before rebuilding the same DuckDB database to avoid potential concurrent access conflicts.

The commands below are for separately acquired licensed historical observations in the local data directory. For isolated synthetic builds, use [section 6.7 of the warehouse guide](../analytics/README.md#67-build-and-test-using-synthetic-data), including its separate target and log directories. Verify the selected database and source paths before running dbt.

From the repository root:

```bash
source .dbtvenv/bin/activate

export RAILPULSE_ROOT="$(pwd)"

export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/railpulse.duckdb"

mkdir -p data/analytics
```

Build and validate the warehouse:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics
```

Generate the analytical documentation:

```bash
dbt docs generate \
    --project-dir analytics \
    --profiles-dir analytics
```

Serve the documentation:

```bash
dbt docs serve \
    --project-dir analytics \
    --profiles-dir analytics \
    --port 8085
```

The documentation is available at:

```text
http://localhost:8085
```

See the [analytical warehouse guide](../analytics/README.md) for model definitions, configuration, analytical data tests and extension procedures.

## 6. Testing and quality assurance

### 6.1 Python application tests

Activate the application environment and run:

```bash
python -m pip check

RAILPULSE_ENABLE_LIVE=false PYTHONPATH=src python -m pytest tests/ -q
```

The test suite covers components including:

- Historical data collection.
- Darwin message parsing.
- Service state reconciliation.
- Feature engineering.
- Prediction interfaces.
- Prediction persistence.
- Live service lifecycle management.
- Historical DuckDB repository.
- FastAPI endpoints.
- Publication file and notebook audits.
- Git hook integration using disposable repositories and a simulated secret scanner.

Historical repository and API tests use synthetic analytical fixtures rather than requiring the production analytical warehouse.

### 6.2 Analytical data tests

Activate the analytical environment and configure the required environment variables.

Run:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics
```

Alternatively, test an existing warehouse:

```bash
dbt test \
    --project-dir analytics \
    --profiles-dir analytics
```

The analytical tests validate model grains, referential integrity, observation statuses, journey consistency and aggregate reconciliation.

The independent numerical integration suite requires a completed synthetic warehouse. Follow the isolated synthetic build workflow in the warehouse guide, then run in `.dbtvenv`:

```bash
python -m pytest analytics/integration_tests/ -v
```

The fixtures check that the selected database contains the intended synthetic services. Do not run this suite against licensed historical data.

### 6.3 Frontend quality checks

From the frontend directory:

```bash
npm audit

npm run lint

npm run build
```

The production build performs TypeScript compilation followed by Vite bundling.

Dependency vulnerabilities should be investigated before applying automated dependency upgrades.

Following dependency changes, repeat the audit, lint and build checks.

### 6.4 Validated testing baseline

The validated development baseline is:

| Check | Result |
|---|---|
| Python dependency consistency | Passed |
| Application Python tests | 99 passed |
| Publication audit tests | 44 passed |
| Git hook integration tests | 11 passed |
| Complete Python suite | 154 passed |
| dbt analytical data tests | 77 passed |
| Complete synthetic dbt build | 89 successful operations |
| Python analytical integration tests | 103 passed |
| npm security audit | 0 vulnerabilities reported |
| Frontend ESLint | Passed |
| TypeScript compilation and Vite build | Passed |
| Repository secret scan | Passed |

The automated test inventory contains 334 tests: 154 Python tests, 77 dbt data tests and 103 analytical integration tests. The dbt build operation count includes its 77 data tests and must not be counted again. The Python suite was rerun during publication safeguard development; analytical and frontend results are from the preceding validated baseline. The real Gitleaks integration was also tested separately against synthetic credentials in a disposable local repository.

These results describe a particular repository and dependency state. Reverify them after changes; synthetic software validation does not establish actual railway performance or predictive skill.

### 6.5 Continuous integration

Six GitHub Actions workflows are defined:

| Workflow | Validation |
|---|---|
| `.github/workflows/python-ci.yml` | Application dependencies, Python syntax and automated tests |
| `.github/workflows/analytics-ci.yml` | Isolated synthetic dbt build and numerical integration tests |
| `.github/workflows/frontend-ci.yml` | npm installation, audit, lint and build |
| `.github/workflows/security-ci.yml` | Git history secret scan using Gitleaks |
| `.github/workflows/notebook-ci.yml` | Notebook structural validation, publication audit and documentation links |
| `.github/workflows/publication-ci.yml` | Committed file policy and complete available Git history audit |

The workflows support validation without licensed railway datasets or external railway credentials. The analytical workflow generates its own deterministic fixtures and uses isolated source, database, target and log directories.

All six workflows run on pull requests without path filters. Selected workflows retain push path filters; publication and security checks run on every push. CI provides a further validation layer after upload, not a preventative barrier against initial public exposure.

### 6.6 Public notebook validation

Install the additional development dependencies in the application environment:

```bash
python -m pip install -r requirements-dev.txt
python scripts/audit_public_notebooks.py --notebook-dir notebooks
```

Review notebook source, metadata and outputs before publication. See [notebook documentation](../notebooks/README.md). Automated audits supplement, rather than replace, manual review.

The standalone notebook auditor uses nbformat schema validation and shares publication content checks with the Git blob auditor. Errors block validation; warnings require review.

### 6.7 Documentation integrity

Internal Markdown links can be validated from the repository root:

    python scripts/check_documentation_links.py

The checker examines tracked and non-ignored untracked Markdown
documents, relative file and directory links, image references
and conventional Markdown heading anchors.

Linked targets must belong to the prospective repository source
tree. This helps detect references to excluded local datasets,
removed screenshots and other files unavailable in a fresh checkout.

External URLs are not accessed. The checker is a lightweight
development utility rather than a complete Markdown parser.


## 7. Common troubleshooting

### 7.1 dbt command not found

Check the active Python environment.

dbt is installed in `.dbtvenv`, not `rpvenv`.

```bash
deactivate

source .dbtvenv/bin/activate

dbt --version
```

Do not install an unrelated operating-system package in response to shell command suggestions.

### 7.2 Python cannot import RailPulse

Ensure the command is being executed from the repository root with the correct environment active.

```bash
export PYTHONPATH=src
```

### 7.3 Historical API returns HTTP 503

Check that:

- The analytical database has been built.
- The configured database path is correct.
- The database is accessible.
- Another process is not holding an incompatible database lock.

The historical API is designed to report warehouse unavailability without necessarily preventing the live endpoints from operating.

### 7.4 DuckDB database locking

Stop the application and any other processes accessing the analytical database before rebuilding it.

The current development workflow does not provide atomic publication of rebuilt warehouses.

### 7.5 Port already in use

The principal development ports are:

| Port | Service |
|---|---|
| 8001 | Integrated FastAPI backend |
| 5174 | Vite development server |
| 8085 | dbt documentation server |

Inspect listening processes using:

```bash
ss -ltnp | grep -E ':(8001|5174|8085)\b'
```

Stop the appropriate existing process or select an alternative port.

If the backend port changes, update the Vite proxy configuration accordingly.

### 7.6 Frontend displays a blank screen

Check:

- Browser developer console errors.
- Network requests to `/api`.
- Backend availability.
- Vite terminal output.
- Whether cached frontend resources are stale.

A hard refresh or private browsing session can help diagnose browser caching problems.

If the problem persists, investigate the underlying JavaScript or network error rather than treating cache clearing as a permanent solution.

### 7.7 Live dashboard contains no services

Check whether live predictions are enabled.

If enabled, investigate:

- Darwin authentication configuration.
- Consumer connectivity and incoming messages.
- Availability of trained model artefacts.
- Whether relevant services are currently operating.
- Backend logs and the health endpoint.

An empty live dashboard is expected when running in historical-only mode.

### 7.8 Publication hook rejects a commit or push

Read the reported audit category and inspect the affected staged files or
outgoing commits locally. Do not paste credentials or restricted data into
issue reports. Verify that Python and Gitleaks are available on `PATH`.
A shallow clone must be completed before a push can pass the history audit.
If a secret has already been exposed, revoke or rotate it and investigate
its exposure; deleting the file in a later commit is not sufficient.
Do not bypass a failed hook as a routine troubleshooting measure.

## 8. Repository hygiene and publication safeguards

### 8.1 Publication policy

The public repository is a source-code distribution, not a distribution of
licensed railway observations, trained models, operational databases or
private research outputs. Keep these materials, credentials, logs and local
build artefacts outside the tracked source tree. See the
[publication policy](data_sources_and_licensing.md).

The public history is separate from the original private development history.
Do not merge, fetch into this repository or push the original private history
as part of routine development. Removing a file from the current tree does
not remove it from earlier Git objects.

The publication auditor uses an explicit file-type and path policy, with
specific exceptions for required configuration and reference files. It rejects
prohibited paths, unsupported Git entry types, non-text content and notebook
publication errors. Files larger than 256 KiB generate a warning; files larger
than 1 MiB are rejected. Review warnings and any proposed policy exceptions
before publication. An allowed extension is not evidence of redistribution rights.

### 8.2 Activate local Git hooks

The version-controlled hooks are in `.githooks/`. Git does not activate these
automatically when cloning. From the repository root, first inspect any
existing hook configuration:

```bash
git config --show-origin --get core.hooksPath
```

No output normally means no custom path is configured. If an existing path
is configured, review it before replacing it. After verifying the hook files
and installing the dependencies in section 2.3, activate them for this clone:

```bash
git config --local core.hooksPath .githooks
git config --show-origin --get core.hooksPath
```

The pre-commit hook audits the Git index and scans the staged diff with
Gitleaks. The pre-push hook audits the complete ancestry of the outgoing
commit objects and scans their history for secrets. Both block on validation
errors or scanner failures, including a missing scanner. Warnings from the
publication auditor alone are non-blocking.

The pre-push policy permits branch references and lightweight tags pointing
to commits, and permits deletions in those namespaces. Annotated tags and
other reference namespaces are rejected. Complete, non-shallow history is
required. These restrictions are deliberate conservative publication choices.

### 8.3 Manual review and audits

Before committing, inspect the exact staged changes locally:

```bash
git status --short
git diff --check
git diff --cached --check
git diff --cached --stat
git diff --cached
python3 scripts/audit_publication.py --staged
```

To inspect committed content and history:

```bash
python3 scripts/audit_publication.py --commit HEAD
python3 scripts/audit_publication.py --history
python3 scripts/audit_publication.py --history-from HEAD
```

The history mode inspects locally referenced history and HEAD; the explicit
history mode inspects the specified commit ancestry. The auditor checks Git
blobs rather than unstaged working-tree contents.

Run the local safeguards manually when diagnosing problems:

```bash
.githooks/pre-commit
gitleaks git . --log-opts="--all" --redact=100
```

### 8.4 Limitations

Ignore rules do not remove already tracked files. Hooks can be bypassed or
changed locally and must be enabled separately in each clone. The checks do
not comprehensively validate commit messages, reference names, Git metadata,
scanner configuration or restricted information embedded in permitted text
files. Secret scanning is heuristic and does not establish licensing compliance.
CI runs after content reaches the remote. Manual review before pushing remains
essential, including review of notebook source, diagnostic captures and
redistribution permissions. Do not publish private material merely because an
automated check passes.

## 9. Deployment considerations

The current development configuration is not intended to constitute a production deployment.

Public deployment will require consideration of:

- Railway data licensing and redistribution permissions.
- Production dependency management.
- Secure external service configuration.
- Frontend static file hosting.
- Production reverse proxy configuration.
- HTTPS and access controls where appropriate.
- Analytical database publication and updates.
- Operational monitoring.
- Live consumer lifecycle and resource requirements.

The Vite development proxy is not included in the compiled frontend application.

A production hosting arrangement must therefore route browser requests under `/api` to the backend, preserving the expected API paths.

A synthetic historical-only deployment provides a potential initial public demonstration without a continuously running live consumer. Licensed-data operation requires separate data environments, applicable territorial and recipient access controls, and confirmation of publication permissions. Server-side enforcement, origin protection, cache isolation and explicit application capabilities remain planned work. Disabling the live consumer or changing footer text does not enforce access restrictions. See the [publication policy](data_sources_and_licensing.md).

## 10. Recommended development workflow

For routine changes:

1. Create or select an appropriate Git feature branch.
2. Activate the relevant development environment.
3. Implement the change and associated tests.
4. Run the relevant application, analytical or frontend checks.
5. Review any affected documentation.
6. Inspect the Git diff and staged files.
7. Ensure the local publication hooks are active; commit and push the reviewed feature branch.
8. Open a pull request and review the six CI checks before merging.
9. Update local `main` after the merge.

Branch protection is planned; do not assume these checks are enforced by GitHub until the repository settings have been verified.

For changes affecting multiple application layers, validate the complete integrated workflow before merging.

The objective is to maintain a reproducible and testable development process while allowing the analytical, predictive and presentation layers to evolve independently.
