# RailPulse

[![Python CI](https://github.com/awr25/railpulse/actions/workflows/python-ci.yml/badge.svg)](https://github.com/awr25/railpulse/actions/workflows/python-ci.yml)
[![Analytics CI](https://github.com/awr25/railpulse/actions/workflows/analytics-ci.yml/badge.svg)](https://github.com/awr25/railpulse/actions/workflows/analytics-ci.yml)
[![Frontend CI](https://github.com/awr25/railpulse/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/awr25/railpulse/actions/workflows/frontend-ci.yml)
[![Security CI](https://github.com/awr25/railpulse/actions/workflows/security-ci.yml/badge.svg)](https://github.com/awr25/railpulse/actions/workflows/security-ci.yml)
[![Notebook CI](https://github.com/awr25/railpulse/actions/workflows/notebook-ci.yml/badge.svg)](https://github.com/awr25/railpulse/actions/workflows/notebook-ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**Real-time railway delay prediction and historical performance analytics**

RailPulse is an end-to-end data science and analytics engineering project exploring how historical and real-time railway data can be used to understand service performance and predict journey delays.

Using UK railway data, the platform combines historical data ingestion, dimensional data modelling, statistical analysis, machine learning and real-time stream processing within a single interactive application.

## Application

RailPulse provides two complementary views of railway performance.

### Live railway predictions

- Real-time ingestion and processing of Darwin railway updates.
- Tracking of active train services and calling points.
- Machine learning-based estimation of the probability of destination arrival delays.
- Interactive monitoring of ongoing journeys.
- Persistence of predictions and completed journey outcomes for subsequent evaluation.

### Historical railway analytics

- Historical service data collection through the HSP API.
- A validated analytical warehouse built using dbt and DuckDB.
- Corridor-level punctuality and journey duration analysis.
- Time-of-day performance and daily delay trends.
- Interactive date range selection.
- Calendar-based visualisation of historical data coverage.
- Explicit quantification of missing observations and data quality.

A central principle of RailPulse is that analytical results should be interpreted in the context of the quality, completeness and representativeness of the underlying data.

Missing observations are not automatically classified as cancellations or treated as zero delay.

## System architecture

RailPulse separates historical analytical workloads from real-time operational processing.

```mermaid
flowchart TD
    HSP[Historical HSP API] --> HC[Historical data collection]
    HC --> CACHE[Cached JSON responses]
    CACHE --> PARQUET[Processed Parquet datasets]
    PARQUET --> DBT[dbt transformations and validation]
    DBT --> DUCKDB[(DuckDB analytical warehouse)]
    DUCKDB --> HR[Historical analytics repository]
    PARQUET --> FE[Feature engineering]
    FE --> TRAIN[Model training and evaluation]
    TRAIN --> MODEL[Trained model artifacts]
    DARWIN[Live Darwin Kafka feed] --> WORKER[Live processing worker]
    WORKER --> ENGINE[Service state and prediction engine]
    MODEL --> ENGINE
    ENGINE --> SQLITE[(SQLite prediction and outcome store)]
    ENGINE --> LS[Live service]
    HR --> API[FastAPI]
    LS --> API
    API --> REACT[React and TypeScript frontend]
    REACT --> HIST[Historical analytics dashboard]
    REACT --> LIVE[Live prediction dashboard]
```

The historical processing pathway is designed around reproducible batch transformations and analytical queries.

The live processing pathway maintains evolving train service state and generates predictions as new railway observations become available.

Separating these workloads allows historical analytics to operate independently of the live railway feed.

## Technical stack

| Area | Technologies |
|---|---|
| Data ingestion | Python, REST APIs, Confluent Kafka |
| Data processing | pandas, NumPy, PyArrow, Parquet |
| Analytics engineering | dbt Core, DuckDB, SQL |
| Machine learning | scikit-learn, logistic regression, joblib |
| Operational persistence | SQLite |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | React, TypeScript, Vite, Recharts |
| Testing and validation | pytest, dbt data tests, TypeScript, ESLint, GitHub Actions |
| Development | Git, Linux, Jupyter |

## Historical dataset

The historical analytics implementation supports four
initial directional UK railway corridors.

| Corridor | Origin | Destination |
|---|---|---|
| Cambridge to London King's Cross | CBG | KGX |
| Edinburgh to York | EDB | YRK |
| Peterborough to York | PBO | YRK |
| York to Peterborough | YRK | PBO |

Historical observations are collected for explicitly
defined corridors, date ranges and operating-day
sampling patterns.

The analytical warehouse distinguishes between source
observations, distinct station calls, individual train
services and corridor journeys.

A train service may contribute to more than one corridor.
Corridor journey counts therefore differ from the number
of distinct train services.

Historical samples are not intended to represent
comprehensive UK railway activity. Sampling patterns
and observation coverage must be considered when
interpreting results or comparing corridors.

Actual railway datasets and associated empirical research
outputs are maintained separately from the public source
repository.

### Historical collection

Historical data is collected using the HSP API and processed into Parquet datasets.

Long collection periods are divided into independently processed weekly chunks. Cached API responses and existing processed files allow interrupted collection workflows to be resumed without unnecessarily repeating requests.

## Analytical data model

The historical warehouse is implemented using a layered dbt project.

| Layer | Purpose |
|---|---|
| Staging | Source ingestion, standardisation and provenance |
| Intermediate | Deduplication and reconciliation of station observations |
| Core | Service, station-call and corridor-journey facts and dimensions |
| Marts | Aggregated performance, daily trends, hourly trends and coverage |

Explicit data grains are maintained throughout the warehouse.

The core analytical models distinguish between:

- Individual train services.
- Station calls within a service.
- Journeys between defined corridor endpoints.
- Membership of services in multiple corridors.

Automated dbt tests validate uniqueness, referential integrity, endpoint consistency, journey duration calculations and reconciliation of aggregated metrics.

## Analytical methodology

RailPulse explicitly distinguishes observed railway performance from the completeness of the underlying observations.

Key analytical principles include:

- Preservation of original observations and source provenance.
- Identification of implausible timestamps and delay values.
- Separation of missing observations from valid delay measurements.
- Explicit denominators for punctuality and coverage metrics.
- Comparison of scheduled and actual journey durations using matched observations.
- Presentation of median and upper-percentile delays alongside mean delays.
- Preservation of unsampled dates when visualising temporal trends.

### Why observation coverage matters

Observed punctuality statistics describe services for
which usable arrival observations are available.

If observation availability is related to service
characteristics or operational disruption, the observed
population may not be representative of all sampled
journeys.

For example, services with complete observations may
differ systematically from those with incomplete
observations in their scheduled journey durations,
stopping patterns or operating conditions.

Consequently, apparently good observed punctuality
should not necessarily be interpreted as evidence of
good overall railway performance.

RailPulse presents observation coverage alongside
performance statistics and distinguishes unsampled
periods from periods with incomplete observations.

Further research will investigate informative missingness,
population selection and the sensitivity of performance
estimates to incomplete outcome availability.

## Machine learning

The initial prediction models estimate the probability that a train will arrive at its monitored destination at least ten minutes late.

The Cambridge baseline uses logistic regression with features including:

| Feature | Description |
|---|---|
| Current departure delay | Observed delay at the current station |
| Scheduled minutes remaining | Scheduled time remaining until destination arrival |
| Stops remaining | Number of remaining calling points |
| Scheduled hour | Time-of-day information |
| Current location | Station at which the observation was made |

The model combines numerical and categorical features within a scikit-learn pipeline.

The Cambridge training workflow stores model metadata alongside the trained estimator, including the training period, feature definitions, number of services and prediction threshold.

During live operation, predictions are updated as new observations become available.

The live processing system also maintains service lifecycle state, removes expired observations and records completed journey outcomes.

Further work will focus on prediction performance at different stages of a journey, probability calibration, comparison with simpler baselines and ongoing model monitoring.

## Repository structure

```text
railpulse/
├── .github/workflows/         # Application, analytics, frontend, security and notebook CI
├── analytics/                 # dbt analytical warehouse
│   ├── integration_tests/     # Synthetic data and numerical tests
│   ├── macros/
│   ├── models/
│   │   ├── staging/
│   │   ├── intermediate/
│   │   ├── core/
│   │   └── marts/
│   ├── seeds/
│   └── tests/
├── data/                      # Local data (excluded from Git)
├── docs/                      # Project documentation
├── frontend/                  # React and TypeScript application
├── models/                    # Local trained model artifacts (excluded from Git)
├── notebooks/                 # Exploratory analysis and model development
├── scripts/                   # Development and operational utilities
├── src/
│   └── railpulse/
│       ├── api/               # HTTP API and live services
│       ├── data/              # Data ingestion and parsing
│       ├── features/          # Feature engineering
│       ├── models/            # Model training and inference
│       └── pipelines/         # Data processing workflows
├── tests/                     # Python automated tests
├── requirements.txt
├── requirements-analytics.txt
└── requirements-dev.txt
```

The local `data/` and `models/` directories are not
distributed with the source repository. They are
populated separately when running the relevant
collection, training and analytical workflows.

Exploratory notebooks are distributed without saved
execution outputs.

## Getting started

### Development environment

The application has been developed using:

- Ubuntu 24.04
- Python 3.14.4
- Node.js 22.22.1
- npm 9.2.0
- dbt Core 1.12.7
- DuckDB 2.0.1

Separate Python virtual environments are used for the application and dbt analytical workflows. See `.env.example` and the [development guide](docs/development.md) for environment configuration.

Run the following commands from the repository root unless otherwise stated.

### 1. Create the application environment

```bash
python3.14 -m venv rpvenv
source rpvenv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

### 2. Create the analytics environment

```bash
deactivate
python3.14 -m venv .dbtvenv
source .dbtvenv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-analytics.txt
```

### 3. Build the historical warehouse

For historical analysis using actual railway observations,
appropriately licensed source Parquet files must be
available under `data/processed/hsp/`.

These datasets are not included in the repository.

To validate the analytical pipeline without railway
data or API credentials, use the independent synthetic
analytical validation workflow described below.

```bash
export RAILPULSE_ROOT="$(pwd)"
mkdir -p data/analytics
export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/railpulse.duckdb"
dbt build \
    --project-dir analytics \
    --profiles-dir analytics
```

This builds the analytical models and executes the associated data quality tests.

### 4. Start the backend

Activate the application environment:

```bash
deactivate
source rpvenv/bin/activate
```

To run the historical analytics application without connecting to the live Darwin feed:

```bash
RAILPULSE_ENABLE_LIVE=false \
PYTHONPATH=src \
python -m uvicorn railpulse.api.live_app:app \
    --host 127.0.0.1 \
    --port 8001
```

Historical-only mode does not require Darwin credentials or trained model artifacts.

It does require a populated historical analytical warehouse.

The interactive API documentation is available at `http://localhost:8001/docs`.

### 5. Start the frontend

In a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5174` and select the historical analytics view.

The Vite development server proxies API requests to the FastAPI backend.

### 6. Enable live predictions

Live operation additionally requires access to the Darwin railway feed and the relevant trained model artifacts.

Configure the following environment variables:

```text
RDM_DARWIN_USERNAME
RDM_DARWIN_PASSWORD
RDM_DARWIN_CONSUMER_GROUP
```

The current live service expects trained model artifacts in the local `models/` directory.

Once the required credentials and models are available, start the backend with:

```bash
RAILPULSE_ENABLE_LIVE=true \
PYTHONPATH=src \
python -m uvicorn railpulse.api.live_app:app \
    --host 127.0.0.1 \
    --port 8001
```

The live worker is currently designed for single-process operation.

Credentials must not be committed to the repository.

## Testing and validation

### Python

With the application environment activated:

```bash
RAILPULSE_ENABLE_LIVE=false PYTHONPATH=src python -m pytest tests/
```

The automated tests cover data parsing, feature engineering, live prediction processing, service state management, historical repository queries and API behaviour.

### Analytics

With the analytics environment activated and the warehouse environment variables configured:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics
```

Generate and serve the dbt documentation:

```bash
dbt docs generate \
    --project-dir analytics \
    --profiles-dir analytics
dbt docs serve \
    --project-dir analytics \
    --profiles-dir analytics \
    --port 8085
```

### Frontend

```bash
cd frontend
npm audit
npm run lint
npm run build
```

These checks validate dependency security advisories, frontend code quality, TypeScript compilation and production bundling.

### Reproducible synthetic analytical validation

The analytical pipeline can also be built and tested without real railway data or API credentials. With `.dbtvenv` activated, run the following from the repository root:

```bash
(
    set -e
    export RAILPULSE_ROOT="$(mktemp -d /tmp/railpulse-ci-XXXXXX)"
    export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/test.duckdb"

    python analytics/integration_tests/generate_synthetic_data.py \
        --root "$RAILPULSE_ROOT"

    dbt build \
        --project-dir analytics \
        --profiles-dir analytics \
        --target-path "$RAILPULSE_ROOT/dbt-target" \
        --log-path "$RAILPULSE_ROOT/dbt-logs"

    python -m pytest analytics/integration_tests/ -v --tb=short
)
```

The subshell preserves the existing environment variables. Synthetic data and the test warehouse are created outside the repository, leaving the real historical warehouse unchanged. The temporary directory is retained for inspection.

The expected results are 89 successful dbt build tasks (11 models, 77 data tests and one seed) and 103 passing numerical integration tests.

## Continuous integration and automated validation

RailPulse uses five independent GitHub Actions workflows to validate the application, analytical warehouse, frontend, repository security and notebook publication safety.

| Workflow | Validation |
|---|---|
| Python CI | Python syntax, application logic, API endpoints, feature engineering, prediction models and historical data access |
| Analytics CI | Reproducible dbt warehouse construction, data integrity and independent numerical validation |
| Frontend CI | Dependency auditing, linting, TypeScript compilation and production build |
| Security CI | Automated credential and secret scanning across Git history using Gitleaks |
| Notebook CI | Notebook schema validation, structural publication checks and heuristic source-content auditing |

The analytical workflow generates a deterministic synthetic railway dataset and constructs an isolated DuckDB warehouse from scratch. The dataset deliberately includes overlapping corridor memberships, duplicate source observations, missing observations, implausible timestamps, overnight journeys and unsampled corridors.

Numerical integration tests independently verify journey reconstruction, observation validity, statistical aggregations, delay thresholds, quantiles, weighted performance metrics and coverage calendar semantics. The synthetic tests also identified an edge case in the mart reconciliation test for corridors with no sampled journeys, which has been corrected.

The current validation suite comprises:

- 99 Python application tests.
- 77 dbt data quality and integrity tests.
- 103 analytical numerical integration tests.

All five workflows operate without railway API
credentials, production databases or pre-trained model
artifacts.

The application, analytics, frontend and notebook workflows run
when their relevant files change. The security workflow
scans Git history on pushes and pull requests.

All five workflows can also be triggered manually.

Automated secret scanning is an additional safeguard
and does not replace manual review of repository content
and data provenance.

The tests cover the specified synthetic scenarios rather than every possible railway data anomaly. Completely empty warehouses, conflicting duplicate observations and daylight-saving transitions remain areas for further integration testing.

## Further documentation

- [System architecture](docs/architecture.md)
- [Historical analytical methodology](docs/historical_analytics.md)
- [dbt analytical warehouse](analytics/README.md)
- [Development workflows](docs/development.md)
- [Frontend development](frontend/README.md)
- [Exploratory research notebooks](notebooks/README.md)
- [Scientific research roadmap](docs/research_roadmap.md)
- [Data sources, licensing and publication policy](docs/data_sources_and_licensing.md)

## Development roadmap

### Implemented

- Historical railway data ingestion and caching.
- Historical feature engineering and baseline model development.
- Real-time Darwin message processing.
- Live prediction engine and service lifecycle management.
- Prediction and outcome persistence.
- FastAPI backend.
- Responsive live prediction dashboard.
- dbt and DuckDB analytical warehouse.
- Historical analytics API and dashboard.
- Interactive temporal trends and data coverage visualisation.
- Automated Python and analytical data quality tests.
- Reproducible synthetic analytical test datasets and numerical integration tests.
- Independent GitHub Actions workflows for application, analytics, frontend, security and notebook publication validation.
- Technical architecture, analytical methodology and development documentation.
- Shared application attribution and experimental prediction disclaimer.
- Documented data publication policy and scientific research roadmap.

### Planned

- Repository hygiene and public-safe Git history preparation.
- Public application deployment.
- Independently generated synthetic demonstration application.
- Geographical and recipient access controls for licensed data.
- Expanded historical corridor and temporal coverage.
- Reproducible model training and evaluation datasets.
- Point-in-time validation of historical and operational predictors.
- Model evaluation at different stages of a journey.
- Investigation of missing outcomes and population shift.
- Corridor-specific and shared predictive models.
- Spatio-temporal network feature engineering.
- Evaluation of network-enhanced delay predictions.
- Probability calibration and operational model monitoring.
- Probabilistic modelling of future delay accumulation.
- Exploratory latent spatio-temporal network state modelling.
- Natural language exploration of historical railway
  performance using large language models.

The [scientific research roadmap](docs/research_roadmap.md)
describes the proposed research work packages, evaluation
methodology and anticipated scientific outputs in more detail.

## Data sources and limitations

RailPulse uses UK railway data accessed through the
Historical Service Performance (HSP) API and the
Darwin real-time railway information feed.

Railway data is supplied by Rail Delivery Group
(National Rail) through the Rail Data Marketplace.

Access to actual railway information is subject to
applicable data licensing, territorial and recipient
restrictions.

The source repository does not include licensed railway
datasets, trained model artifacts derived from those
datasets or saved empirical research outputs.

Independently generated synthetic datasets support
reproducible analytical validation without access to
the original railway observations.

Historical data coverage varies by corridor, date and
observation availability. Historical statistics should
be interpreted in the context of the underlying sampling
patterns and observation completeness.

RailPulse is an independent research and development
project. It is not endorsed by or affiliated with
Rail Delivery Group, National Rail or the Rail Data
Marketplace.

Railway information and analytical outputs may be
incomplete, inaccurate or delayed. Predictions are
experimental and should not be relied upon for
operational, safety-critical or travel decisions.

See the [data sources, licensing and publication policy](docs/data_sources_and_licensing.md) for further information.

## Software licence

The independently developed RailPulse software is licensed
under the Apache License, Version 2.0.

See [LICENSE](LICENSE) for the full licence terms and
[NOTICE](NOTICE) for copyright and attribution information.

The software licence permits use, modification and
redistribution of the covered software, subject to its terms.

It does not grant access to third-party railway datasets,
override railway data agreements or grant rights to
separately licensed materials.

Passenger station reference information derived from the
Department for Transport's NaPTAN dataset retains its
Open Government Licence v3.0 licensing status and attribution.

See the [data sources, licensing and publication policy](docs/data_sources_and_licensing.md) for further information.
