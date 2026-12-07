# RailPulse Analytical Warehouse

## 1. Overview

The RailPulse analytical warehouse transforms historical railway service observations into validated, structured datasets for railway performance analysis.

The warehouse is implemented using dbt Core and DuckDB, with historical Parquet files as its primary data source.

Its responsibilities include:

- Standardising historical railway observations.
- Preserving source provenance.
- Deduplicating observations retrieved through overlapping corridor collections.
- Modelling services, station calls and directional corridor journeys.
- Validating historical timestamps and observation completeness.
- Calculating consistent railway performance metrics.
- Providing analytical tables for the historical dashboard and future analytical applications.

The warehouse operates independently of the live railway prediction pipeline and does not require a running Kafka consumer or live railway API credentials.

The complete warehouse can also be built and tested using independently generated synthetic observations, without railway API credentials or licensed datasets. Actual railway observations and derived databases are maintained separately from the public source tree.

For further information, see:

- [RailPulse project overview](../README.md)
- [System architecture](../docs/architecture.md)
- [Historical analytical methodology](../docs/historical_analytics.md)
- [Data sources, licensing and publication policy](../docs/data_sources_and_licensing.md)
- [Scientific research roadmap](../docs/research_roadmap.md)

## 2. Technology and dependencies

The analytical warehouse uses a separate Python virtual environment from the main RailPulse application.

| Component | Validated version |
|---|---|
| Python | 3.14 |
| dbt Core | 1.12.7 |
| dbt DuckDB adapter | 1.11.1 |
| DuckDB | 2.0.1 |

The analytical dependencies are pinned in `requirements-analytics.txt` at the repository root.

Two Python environments are maintained:

| Environment | Purpose |
|---|---|
| `rpvenv` | Data collection, machine learning, live prediction, FastAPI and application tests |
| `.dbtvenv` | Analytical warehouse development, dbt builds, data tests and documentation |

Both environments include DuckDB, but dbt is installed only in the analytical environment.

The project currently uses dbt Core v1.

## 3. Project structure

```text
analytics/
├── README.md
├── dbt_project.yml
├── profiles.yml
├── macros/
│   ├── journey_metrics.sql
│   ├── test_unique_combination.sql
│   └── timestamp_utils.sql
├── models/
│   ├── staging/
│   │   ├── _hsp__sources.yml
│   │   ├── _hsp__models.yml
│   │   └── stg_hsp_observations.sql
│   ├── intermediate/
│   │   ├── _intermediate__models.yml
│   │   └── int_hsp_station_calls.sql
│   ├── core/
│   │   ├── _core__models.yml
│   │   ├── dim_corridors.sql
│   │   ├── bridge_service_corridors.sql
│   │   ├── fct_services.sql
│   │   ├── fct_station_calls.sql
│   │   └── fct_corridor_journeys.sql
│   └── marts/
│       ├── _marts__models.yml
│       ├── mart_corridor_performance.sql
│       ├── mart_corridor_daily.sql
│       ├── mart_corridor_hourly.sql
│       └── mart_corridor_coverage.sql
├── seeds/
│   └── corridor_reference.csv
├── integration_tests/
│   ├── generate_synthetic_data.py
│   ├── conftest.py
│   ├── test_station_calls.py
│   ├── test_corridor_journeys.py
│   └── test_performance_marts.py
└── tests/
    └── assert_*.sql
```

Generated dbt artefacts, logs and local database files are not intended to form part of the version-controlled analytical source code.

## 4. Installation and configuration

### 4.1 Create the analytical environment

Run the following commands from the RailPulse repository root.

```bash
python3.14 -m venv .dbtvenv

source .dbtvenv/bin/activate

python -m pip install -r requirements-analytics.txt

python -m pip check

dbt --version
```

If the analytical environment already exists, it is sufficient to activate it.

When switching from the main application environment:

```bash
deactivate

source .dbtvenv/bin/activate
```

### 4.2 Configure environment variables

For a local build using separately acquired licensed observations, run from the repository root. For a credential-free synthetic build, follow section 6.7 instead.

```bash
export RAILPULSE_ROOT="$(pwd)"

export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/railpulse.duckdb"

mkdir -p "$RAILPULSE_ROOT/data/analytics"
```

| Environment variable | Purpose |
|---|---|
| `RAILPULSE_ROOT` | Root directory used to locate historical source data |
| `RAILPULSE_ANALYTICS_DB` | Path to the DuckDB analytical database |

These variables allow the same dbt project to operate against different source datasets and database locations.

This is particularly useful for isolated development environments, synthetic data testing and continuous integration. Verify both environment variables before rebuilding or querying a warehouse to avoid accidentally using a previous synthetic or licensed-data environment.

### 4.3 dbt project configuration

The `dbt_project.yml` file defines the project structure, materialisation strategy and configurable analytical parameters.

| Setting | Value |
|---|---|
| Project name | `railpulse` |
| Project version | `0.1.0` |
| Profile | `railpulse` |
| Staging materialisation | View |
| Intermediate materialisation | View |
| Core materialisation | Table |
| Mart materialisation | Table |

The current timestamp validation parameters are:

```yaml
vars:
  minimum_plausible_delay_min: -60
  maximum_plausible_delay_min: 360
```

These parameters define provisional plausibility bounds for historical delay observations.

They can be overridden for experimental builds using the dbt `--vars` option.

### 4.4 Database profile

The project-local `profiles.yml` configures DuckDB:

```yaml
railpulse:
  target: dev

  outputs:
    dev:
      type: duckdb
      path: "{{ env_var('RAILPULSE_ANALYTICS_DB') }}"
      schema: main
      threads: 4
```

The warehouse does not require database credentials or an external database server.

The analytical DuckDB database is separate from the SQLite database used to persist live predictions and observed outcomes.

## 5. Historical source data

### 5.1 External source

The warehouse defines one external dbt source:

```text
hsp.observations
```

The source is configured in:

```text
models/staging/_hsp__sources.yml
```

DuckDB reads the historical Parquet files directly using:

```sql
read_parquet(
    '{{ env_var("RAILPULSE_ROOT") }}/data/processed/hsp/*.parquet',
    filename = true,
    union_by_name = true
)
```

The source files must be available before the warehouse can be built.

Historical data collection and parsing are performed by the Python components of RailPulse rather than by dbt.

The warehouse does not make requests to the external HSP API during a build. The synthetic generator creates compatible Parquet files with the required schema and filename conventions. Both data environments use the same transformation code.

### 5.2 Source schema

The principal source fields are:

| Field | Description |
|---|---|
| `rid` | Railway service identifier |
| `date` | Service date |
| `toc` | Train operating company code |
| `sequence` | Ordered location sequence within the service |
| `location` | Station or location code |
| `scheduled_arrival` | Scheduled arrival timestamp |
| `scheduled_departure` | Scheduled departure timestamp |
| `actual_arrival` | Actual arrival timestamp |
| `actual_departure` | Actual departure timestamp |
| `arrival_delay_min` | Source-derived arrival delay |
| `departure_delay_min` | Source-derived departure delay |
| `late_canc_reason` | Available delay or cancellation reason code |

The staging model additionally retains the source filename and extracts the corridor identifier from it.

Source filenames must therefore follow the corridor naming convention used by the historical collection pipeline, containing a directional corridor code such as `cbg_kgx_`.

### 5.3 Corridor reference data

Directional corridor definitions are maintained in:

```text
seeds/corridor_reference.csv
```

The current reference data comprises:

| Corridor code | Origin CRS | Destination CRS |
|---|---|---|
| `cbg_kgx` | CBG | KGX |
| `edb_yrk` | EDB | YRK |
| `pbo_yrk` | PBO | YRK |
| `yrk_pbo` | YRK | PBO |

The reference seed separates corridor definitions from the transformation logic.

A service may belong to multiple corridors, and opposite directions are treated as distinct corridor definitions.

## 6. Building and testing the warehouse

All commands in this section assume that:

- The analytical virtual environment is active.
- The working directory is the repository root.
- The required environment variables are configured.
- Compatible historical or synthetic Parquet source files are available.

For a fresh checkout without historical observations, follow section 6.7.

### 6.1 Validate the configuration

```bash
dbt debug \
    --project-dir analytics \
    --profiles-dir analytics
```

### 6.2 Build the complete warehouse

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics
```

This command loads the reference seed, creates or replaces the analytical models and executes the associated data tests in dependency order.

A complete build is the recommended default workflow during analytical development.

### 6.3 Run data tests independently

```bash
dbt test \
    --project-dir analytics \
    --profiles-dir analytics
```

This is useful when validating an existing warehouse without rebuilding every model.

### 6.4 Build selected models

dbt selection syntax can be used to rebuild a specific part of the dependency graph.

For example, rebuild the corridor journey fact and its downstream models:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics \
    --select fct_corridor_journeys+
```

To include upstream dependencies:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics \
    --select +fct_corridor_journeys+
```

Selective builds are useful during development, although a complete build should be performed before committing substantial analytical changes.

### 6.5 Generate interactive documentation

```bash
dbt docs generate \
    --project-dir analytics \
    --profiles-dir analytics
```

Serve the generated documentation locally:

```bash
dbt docs serve \
    --project-dir analytics \
    --profiles-dir analytics \
    --port 8085
```

Open `http://localhost:8085` in a web browser.

The generated documentation provides access to model descriptions, column definitions, compiled SQL and the analytical dependency graph.

Stop the documentation server using `Ctrl+C`.

### 6.6 Return to the application environment

```bash
deactivate

source rpvenv/bin/activate
```

The main application can then query the completed analytical database without requiring dbt to be installed in its own environment.

### 6.7 Build and test using synthetic data

Run from the repository root after creating the analytical environment in section 4.1. The following commands use a fresh temporary directory outside the repository, as required by the synthetic generator.

```bash
source .dbtvenv/bin/activate
export RAILPULSE_ROOT="$(mktemp -d /tmp/railpulse-analytics-test.XXXXXX)"
export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/test.duckdb"
printf 'Synthetic source root: %s\n' "$RAILPULSE_ROOT"
printf 'Synthetic database: %s\n' "$RAILPULSE_ANALYTICS_DB"
python analytics/integration_tests/generate_synthetic_data.py
```

The generator creates deterministic, independently constructed Parquet observations and the analytical database directory. It includes safeguards against writing inside the source repository.

Build the warehouse:

```bash
dbt build \
    --project-dir analytics \
    --profiles-dir analytics \
    --target-path "$RAILPULSE_ROOT/dbt-target" \
    --log-path "$RAILPULSE_ROOT/dbt-logs"
```

The isolated target and log paths avoid overwriting artefacts from other environments. After a successful build, execute the numerical integration tests:

```bash
python -m pytest analytics/integration_tests/ -v
```

The fixtures verify that the database contains the intended synthetic services before checking independently specified numerical expectations. See section 9 for the validation baseline.

Generate and serve synthetic dbt documentation:

```bash
dbt docs generate \
    --project-dir analytics \
    --profiles-dir analytics \
    --target-path "$RAILPULSE_ROOT/dbt-target" \
    --log-path "$RAILPULSE_ROOT/dbt-logs"

dbt docs serve \
    --project-dir analytics \
    --profiles-dir analytics \
    --target-path "$RAILPULSE_ROOT/dbt-target" \
    --log-path "$RAILPULSE_ROOT/dbt-logs" \
    --port 8085
```

Stop the documentation server with `Ctrl+C`. Retain the temporary directory path if you wish to reuse the synthetic warehouse. If separately acquired licensed observations are available, restore the local environment before working with them:

```bash
export RAILPULSE_ROOT="$(pwd)"
export RAILPULSE_ANALYTICS_DB="$RAILPULSE_ROOT/data/analytics/railpulse.duckdb"
```

Changing these variables does not copy or modify either database. Synthetic validation establishes software behaviour, not empirical railway performance or model predictive skill.

## 7. Analytical model catalogue

### 7.1 Staging layer

| Model | Grain | Materialisation |
|---|---|---|
| `stg_hsp_observations` | One source observation | View |

The staging layer standardises source field names and data types while retaining source provenance.

It preserves repeated observations originating from different corridor collections.

### 7.2 Intermediate layer

| Model | Grain | Materialisation |
|---|---|---|
| `int_hsp_station_calls` | One distinct station-call payload, expected to be unique by RID and sequence | View |

The intermediate layer removes identical station-call observations retrieved through overlapping corridor collections.

Source provenance is retained separately in staging.

Conflicting payloads for the same service and sequence are not arbitrarily resolved. Instead, composite uniqueness tests identify these conflicts for investigation.

### 7.3 Core layer

| Model | Grain | Purpose |
|---|---|---|
| `dim_corridors` | `corridor_code` | Directional corridor reference definitions |
| `bridge_service_corridors` | `rid`, `corridor_code` | Many-to-many service-corridor membership |
| `fct_services` | `rid` | Service-level attributes and observation summaries |
| `fct_station_calls` | `rid`, `sequence` | Validated station-level arrival and departure observations |
| `fct_corridor_journeys` | `rid`, `corridor_code` | Validated origin-to-destination journey measurements |

All core models are materialised as tables.

The corridor journey fact is the principal input to the historical performance marts.

It contains scheduled and actual endpoint timestamps, validated delays, journey durations, observation statuses and reason codes.

### 7.4 Analytical marts

| Model | Grain | Purpose |
|---|---|---|
| `mart_corridor_performance` | `corridor_code` | Overall corridor performance |
| `mart_corridor_daily` | `corridor_code`, `service_date` | Daily performance trends |
| `mart_corridor_hourly` | `corridor_code`, `departure_hour` | Performance by scheduled departure hour |
| `mart_corridor_coverage` | `corridor_code`, `service_date` | Calendar-based sampling and observation coverage |

All marts are materialised as tables.

The coverage mart differs from the other marts in that it explicitly represents unsampled dates across the warehouse calendar period.

These dates have zero sampled journeys and undefined observation coverage rather than being interpreted as days with no railway operations.

### 7.5 Model lineage

```mermaid
flowchart TD
    HSP["hsp.observations"] --> STG["stg_hsp_observations"]

    SEED["corridor_reference"] --> DIM["dim_corridors"]

    STG --> INT["int_hsp_station_calls"]
    STG --> BRIDGE["bridge_service_corridors"]

    INT --> SERVICES["fct_services"]
    INT --> CALLS["fct_station_calls"]

    DIM --> JOURNEYS["fct_corridor_journeys"]
    BRIDGE --> JOURNEYS
    SERVICES --> JOURNEYS
    CALLS --> JOURNEYS

    JOURNEYS --> PERFORMANCE["mart_corridor_performance"]
    JOURNEYS --> DAILY["mart_corridor_daily"]
    JOURNEYS --> HOURLY["mart_corridor_hourly"]

    DAILY --> COVERAGE["mart_corridor_coverage"]
    DIM --> COVERAGE
```

This diagram describes the principal transformation dependencies. The generated dbt documentation provides the authoritative project dependency graph, including data tests.

## 8. Reusable macros

### 8.1 Timestamp utilities

Defined in:

```text
macros/timestamp_utils.sql
```

| Macro | Purpose |
|---|---|
| `minutes_between(start_timestamp, end_timestamp)` | Calculate elapsed minutes between timestamps |
| `is_plausible_delay(delay_expression)` | Evaluate a delay against configurable plausibility bounds |

These macros centralise timestamp arithmetic and validation rules.

Null delay expressions are not classified as plausible observations.

### 8.2 Journey performance metrics

Defined in:

```text
macros/journey_metrics.sql
```

The `journey_performance_metrics()` macro centralises the performance calculations shared by the overall, daily and hourly marts.

It calculates:

- Journey counts.
- Valid arrival, departure and duration counts.
- Complete, missing and suspect observation counts.
- Observation coverage percentages.
- Mean scheduled and actual journey durations.
- Matched scheduled journey durations.
- Mean excess journey duration.
- Mean and median arrival delays.
- Upper arrival delay percentiles.
- Lateness counts and percentages.

Jinja iteration generates lateness metrics for thresholds of 5, 10, 15 and 30 minutes.

For example:

```jinja
{% for threshold in [5, 10, 15, 30] %}
```

This avoids duplicating equivalent metric definitions across analytical models.

Conditional lateness percentages use valid arrival observations as their denominator. Observation coverage percentages use all sampled journeys.

The macro uses `nullif` to avoid division by zero and preserve undefined metrics as null values.

For the statistical rationale behind these definitions, see [Historical analytical methodology](../docs/historical_analytics.md).

### 8.3 Composite uniqueness test

Defined in:

```text
macros/test_unique_combination.sql
```

The generic `unique_combination` test validates uniqueness across multiple columns.

This supports analytical models whose grain cannot be represented by a single natural key.

Examples include daily corridor performance and hourly corridor performance.

## 9. Data quality and testing

### 9.1 Generic data tests

Model YAML files define standard and reusable data tests, including:

- `not_null`
- `unique`
- `relationships`
- `accepted_values`
- `unique_combination`

These establish identifier integrity, referential integrity, valid observation statuses and expected analytical grains.

### 9.2 Custom singular SQL tests

The project also contains twelve custom SQL data tests.

| Test | Validation |
|---|---|
| `assert_consistent_services_attributes` | Consistent service date and operator within each RID |
| `assert_unique_station_calls` | Unique intermediate station-call keys |
| `assert_unique_fact_station_calls` | Unique station-call fact keys |
| `assert_unique_service_corridors` | Unique service-corridor memberships |
| `assert_unique_corridor_journeys` | Unique corridor journey keys |
| `assert_station_calls_preserved` | Station-call counts preserved during fact construction |
| `assert_corridor_memberships_preserved` | Expected corridor memberships preserved in journey facts |
| `assert_valid_corridor_endpoints` | Exactly one origin and destination, in the correct sequence |
| `assert_positive_journey_durations` | Non-positive journey durations rejected |
| `assert_consistent_journey_metrics` | Excess journey duration agrees with endpoint delay change |
| `assert_mart_journey_counts_consistent` | Journey counts reconcile across all four marts |
| `assert_valid_performance_metrics` | Selected metric counts, percentage ranges and null behaviour are consistent |

Each singular test returns records that violate the corresponding analytical invariant.

A successful test returns no failing records.

### 9.3 Validated build baseline

The complete warehouse has been successfully built using independently generated synthetic observations. The validated baseline is:

| Component | Count |
|---|---:|
| External sources | 1 |
| Seeds | 1 |
| View models | 2 |
| Table models | 9 |
| Generic data test instances | 65 |
| Custom singular SQL tests | 12 |
| Total data tests | 77 |
| Successful build operations | 89 |
| Warnings | 0 |
| Errors | 0 |
| Skipped operations | 0 |

```text
Completed successfully

PASS=89 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=89
```

The 89 successful build operations include the seed, model materialisations and 77 data tests.

This baseline demonstrates successful execution of the current analytical models and their associated data tests.

It does not replace independent verification of the analytical results against known expected outcomes.

### 9.4 Synthetic analytical integration tests

The independent numerical integration suite covers overlapping corridor memberships, identical duplicate observations, missing endpoints, implausible delays, threshold boundaries, overnight journeys, unsampled dates and configured corridors without observations.

| Integration test module | Test count |
|---|---:|
| `test_station_calls.py` | 27 |
| `test_corridor_journeys.py` | 20 |
| `test_performance_marts.py` | 56 |
| **Total** | **103** |

Tests query the completed warehouse through read-only DuckDB connections and compare calculated results against independently specified expectations. Together with 77 dbt data tests, this gives 180 analytical tests at the validated baseline.

### 9.5 Scope of validation

Successful software validation does not establish the accuracy or completeness of actual source observations, the representativeness of sampling, the validity of missingness assumptions or the predictive performance of machine learning models. These require separate empirical investigation.

## 10. Querying the analytical warehouse

The completed DuckDB database can be queried directly using Python. These examples operate against either synthetic or licensed data according to the configured database path.

From the repository root, with either Python environment active and the database environment variable configured:

```python
import os

import duckdb

database_path = os.environ["RAILPULSE_ANALYTICS_DB"]

with duckdb.connect(database_path, read_only=True) as con:
    con.sql("""
        select
            corridor_code,
            journey_count,
            valid_arrival_count,
            round(valid_arrival_coverage_pct, 2)
                as arrival_coverage_pct,
            round(mean_arrival_delay_min, 2)
                as mean_arrival_delay_min,
            round(late_10min_pct, 2)
                as late_10min_pct
        from main.mart_corridor_performance
        order by corridor_code
    """).show()
```

Daily performance can be investigated using:

```sql
select
    service_date,
    journey_count,
    valid_arrival_count,
    valid_arrival_coverage_pct,
    mean_arrival_delay_min,
    median_arrival_delay_min,
    late_10min_pct
from main.mart_corridor_daily
where corridor_code = 'cbg_kgx'
order by service_date;
```

To investigate journeys with missing or suspect destination arrival observations:

```sql
select
    arrival_observation_status,
    destination_reason_code,
    count(*) as journey_count
from main.fct_corridor_journeys
where corridor_code = 'cbg_kgx'
    and arrival_delay_min is null
group by
    arrival_observation_status,
    destination_reason_code
order by journey_count desc;
```

The historical FastAPI repository queries the materialised analytical tables using read-only DuckDB connections.

The frontend accesses these results through the historical API rather than connecting directly to the database.

## 11. Extending the analytical warehouse

### 11.1 Adding historical observations

To extend an existing corridor:

1. Collect and parse additional historical observations using the RailPulse Python collection pipeline.
2. Write the resulting Parquet files to `data/processed/hsp/`.
3. Verify that the source schema and filename conventions are preserved.
4. Rebuild the analytical warehouse.
5. Review the data test results and resulting observation coverage.

No additional dbt models are required when extending the date range of an existing corridor.

### 11.2 Adding a corridor

To introduce a new directional corridor:

1. Add its definition to `seeds/corridor_reference.csv`.
2. Update the accepted corridor codes in `models/staging/_hsp__models.yml`.
3. Collect and parse historical observations using the corresponding corridor filename convention.
4. Rebuild the warehouse.
5. Validate endpoint ordering, service membership and performance metrics.
6. Verify that the corridor appears correctly in the historical API and dashboard.

The analytical models are largely independent of specific corridor definitions.

Registered corridors need not have source observations. The coverage mart represents unsampled dates for such corridors when other corridors establish a calendar period. The performance, daily and hourly marts do not fabricate observed performance statistics. The reconciliation test accommodates this distinction, which is explicitly covered by synthetic integration tests.

Adding a historical corridor does not automatically enable live delay predictions for that corridor. Live prediction requires separate model and operational configuration.

### 11.3 Adding a shared analytical metric

Where a metric is applicable across the overall, daily and hourly aggregation grains:

1. Define the calculation in `macros/journey_metrics.sql`.
2. Establish the intended denominator and null-handling behaviour.
3. Extend model and column documentation.
4. Add appropriate analytical data tests.
5. Rebuild the affected models.
6. Update the API and frontend types where necessary.

Shared calculations should generally be implemented in the macro rather than duplicated across marts.

### 11.4 Adding a new analytical mart

New marts should define their intended grain explicitly.

For example, a future station-level performance mart might aggregate validated station-call observations by station code, service date and operator.

The appropriate fact model should be selected according to the analytical question.

Aggregation directly from the fact models is preferred where metrics cannot be safely combined from existing aggregates.

For example, an overall arrival delay percentile cannot generally be calculated by averaging daily arrival delay percentiles.

## 12. Operational considerations

### 12.1 Warehouse rebuilding

The current implementation uses views for staging and intermediate transformations, and tables for core models and marts.

The core models and marts are rebuilt rather than maintained incrementally.

This is appropriate for the current dataset size and development workflow.

Incremental materialisation may become beneficial as historical coverage expands substantially.

### 12.2 Concurrent database access

DuckDB is an embedded analytical database.

The application currently uses short-lived read-only connections, while dbt requires write access during warehouse builds.

During local development, stop the application before rebuilding the warehouse if it is accessing the same database file.

A future deployment workflow should build and validate a separate warehouse before publishing it to the application.

This would reduce the risk of exposing partially rebuilt analytical tables or encountering database access conflicts.

### 12.3 Reproducibility

The warehouse is defined by version-controlled SQL models, YAML configuration, macros, seeds and data tests.

Reproducing a particular analytical result also requires the corresponding historical source dataset.

Dependency pinning alone does not guarantee identical results if the underlying source observations have changed.

The DuckDB database is a derived analytical artefact and can be recreated from the source data and transformation definitions. Synthetic fixtures provide a reproducible alternative for software validation. Empirical reproducibility additionally requires source dataset identification, collection metadata and preservation of transformation and modelling configuration.

### 12.4 Continuous integration

The implemented workflow `.github/workflows/analytics-ci.yml` installs and checks pinned dependencies, generates deterministic synthetic Parquet files in an isolated environment, runs the complete dbt build and executes the numerical integration suite. It requires no railway credentials or licensed datasets. Temporary source, database, target and log directories isolate the build.

### 12.5 Data provenance and publication

Identical transformation code does not imply identical publication permissions for its outputs. Licensed observations, derived databases and generated documentation containing licensed information must be managed according to the [data sources, licensing and publication policy](../docs/data_sources_and_licensing.md). Public demonstrations should use independently generated synthetic data unless publication of licensed information has been established as permissible. Server-enforced access policies and separate deployment environments remain planned work.

## 13. Future development

Potential extensions to the analytical warehouse include:

- Expanded synthetic edge cases and deliberate data-quality failure tests.
- Versioned historical source dataset definitions.
- Investigation of informative missingness.
- Classification of cancellations and diversions using validated source information.
- More comprehensive station-level and segment-level analytics.
- Additional temporal and operator-based aggregation dimensions.
- Dynamic analytical queries over selected date ranges.
- Incremental processing as historical data volumes increase.
- Versioned warehouse publication for application deployment.
- Analytical datasets supporting model calibration and monitoring.
- Structured analytical interfaces for natural language queries.

The current warehouse provides a tested foundation for these extensions while maintaining a clear separation between historical data transformation, statistical interpretation and live predictive modelling.

See the [scientific research roadmap](../docs/research_roadmap.md) for the wider analytical and predictive research programme.
