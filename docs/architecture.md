# RailPulse: System Architecture

## 1. Overview

RailPulse combines historical railway performance analytics and real-time machine learning inference within a single application.

The architecture separates four principal workloads:

- Historical data acquisition and processing.
- Analytical data modelling and reporting.
- Machine learning training and evaluation.
- Real-time service monitoring and prediction.

These workloads share railway data concepts and feature definitions but have different execution patterns, storage requirements and operational lifecycles.

### Architectural principles

The design is guided by the following principles:

- Separation of batch analytical processing from continuous operational processing.
- Explicit data grains and component responsibilities.
- Preservation of source observations and data provenance.
- Reproducible historical data processing.
- Consistency between historical training and live inference features.
- Explicit treatment of missing and potentially invalid observations.
- Independent testing of core processing components.
- Proportionate infrastructure choices appropriate to the current scale of the application.
- Separation of software source code from licensed railway datasets and derived research artifacts.
- Independent validation using synthetic data without requiring access to external railway infrastructure.
- Explicit distinction between application execution mode, data provenance and permitted data access.

## 2. Component architecture

```mermaid
flowchart TB
    subgraph Data["Data acquisition and processing"]
        HSP[Historical HSP API]
        Darwin[Darwin Kafka feed]
        Collector[Historical collector]
        Parser[Darwin parser]
        Cache[Cached JSON]
        Parquet[Historical Parquet]

        HSP --> Collector
        Collector --> Cache
        Cache --> Parquet
        Darwin --> Parser
    end

    subgraph Analytics["Historical analytics"]
        DBT[dbt transformations]
        Warehouse[(DuckDB)]
        Repository[Historical repository]

        DBT --> Warehouse
        Warehouse --> Repository
    end

    subgraph ML["Machine learning"]
        Features[Historical feature generation]
        Training[Training and evaluation]
        Artifacts[Model artifacts]

        Features --> Training
        Training --> Artifacts
    end

    subgraph Live["Live processing"]
        State[Darwin service state]
        Engine[Live prediction engine]
        LiveFeatures[Live feature generation]
        Store[(SQLite prediction store)]

        State --> Engine
        Engine --> LiveFeatures
        LiveFeatures --> Engine
        Engine --> Store
    end

    subgraph Application["Application"]
        API[FastAPI]
        Frontend[React application]
        LiveUI[Live dashboard]
        HistoricalUI[Historical dashboard]

        API --> Frontend
        Frontend --> LiveUI
        Frontend --> HistoricalUI
    end

    Parquet --> DBT
    Parquet --> Features
    Parser --> State
    Artifacts --> Engine
    Repository --> API
    Engine --> API
```

The historical analytical warehouse is not required for live inference. Similarly, historical analytics can operate without connecting to the live railway feed.

The historical machine learning training pipeline currently operates on processed historical datasets independently of the dbt warehouse.

## 3. Historical data acquisition

### 3.1 Component responsibilities

| Component | Responsibility |
|---|---|
| `data/hsp_client.py` | Communication with the Historical Service Performance API |
| `data/collector.py` | Service discovery, collection and caching |
| `data/hsp_parser.py` | Conversion of historical service responses into structured station observations |
| `pipelines/collect_historical.py` | Historical collection workflow |
| `pipelines/collect_historical_range.py` | Collection across extended date ranges |
| `pipelines/consolidate_historical.py` | Consolidation of historical datasets |
| `pipelines/build_training_data.py` | Preparation of machine learning training observations |

### 3.2 Collection workflow

Historical collection begins with a specified origin, destination, date range and sampling configuration.

The HSP API is queried to identify relevant railway service identifiers (RIDs). Detailed service information is then retrieved for the identified services.

```mermaid
flowchart LR
    Config[Corridor and date configuration]
    Metrics[HSP service metrics]
    RIDs[Service identifiers]
    Details[HSP service details]
    Cache[Local JSON cache]
    Parser[Historical parser]
    Parquet[Processed Parquet]

    Config --> Metrics
    Metrics --> RIDs
    RIDs --> Details
    Details --> Cache
    Cache --> Parser
    Parser --> Parquet
```

Extended collection periods can be divided into weekly processing windows.

Caching detailed service responses reduces repeated API requests and allows parsing and downstream processing to be repeated independently of the external API.

### 3.3 Historical storage

Processed historical observations are stored in Parquet files.

Parquet was selected because it provides:

- Efficient columnar storage.
- Preservation of structured data types.
- Compatibility with pandas, PyArrow and DuckDB.
- Efficient analytical scanning and column selection.
- Portability without requiring a continuously running database server.

The historical files form the source layer for both analytical processing and machine learning development.

Actual railway observations, cached API responses and derived analytical databases are maintained in local data directories excluded from source control.

The repository contains the collection and transformation implementations, together with independently generated synthetic data fixtures and generation utilities.

This separation allows the software architecture and analytical methodology to be shared independently of the licensed railway observations.

A service collected for a particular corridor may contain station observations outside that corridor. The analytical warehouse therefore distinguishes complete service records from journeys between selected corridor endpoints.

## 4. Analytical warehouse

### 4.1 Technology selection

The analytical warehouse uses dbt Core and DuckDB.

DuckDB provides an embedded analytical database optimised for column-oriented analytical queries. It can query Parquet directly and materialise derived analytical tables without requiring a separate database server.

dbt provides:

- Declarative SQL transformations.
- Explicit model dependencies.
- Reproducible transformation workflows.
- Automated data quality tests.
- Model documentation and lineage visualisation.

The analytical warehouse is built independently of the operational application.

### 4.2 Model lineage

```mermaid
flowchart TD
    Source[Historical HSP Parquet]
    Seed[Corridor reference seed]

    Source --> Staging[stg_hsp_observations]

    Staging --> Intermediate[int_hsp_station_calls]
    Staging --> Bridge[bridge_service_corridors]

    Seed --> Corridors[dim_corridors]

    Intermediate --> Services[fct_services]
    Intermediate --> Calls[fct_station_calls]

    Services --> Journeys[fct_corridor_journeys]
    Calls --> Journeys
    Bridge --> Journeys
    Corridors --> Journeys

    Journeys --> Performance[mart_corridor_performance]
    Journeys --> Daily[mart_corridor_daily]
    Journeys --> Hourly[mart_corridor_hourly]

    Daily --> Coverage[mart_corridor_coverage]
    Corridors --> Coverage
```

### 4.3 Data grains

Maintaining explicit data grains is central to the analytical design.

| Model | Grain |
|---|---|
| `stg_hsp_observations` | Source station observation, including collection provenance |
| `int_hsp_station_calls` | One distinct station call per RID and sequence |
| `dim_corridors` | One defined corridor |
| `bridge_service_corridors` | One service and corridor membership |
| `fct_services` | One railway service |
| `fct_station_calls` | One validated station call per RID and sequence |
| `fct_corridor_journeys` | One service journey per corridor |
| `mart_corridor_performance` | One corridor |
| `mart_corridor_daily` | One corridor and sampled service date |
| `mart_corridor_hourly` | One corridor and scheduled departure hour |
| `mart_corridor_coverage` | One corridor and calendar date within the warehouse coverage period |

A railway service can belong to multiple corridors. Consequently, service counts and corridor journey counts are not interchangeable.

The service-corridor bridge preserves this many-to-many relationship without duplicating the underlying service and station-call facts.

### 4.4 Deduplication and provenance

Historical collection across multiple corridors can retrieve the same railway service more than once.

The staging layer retains the source filename and corridor association. The intermediate layer removes identical station-call observations while preserving the service identifier and location sequence.

Conflicting observations for the same station-call key are not silently resolved through arbitrary record selection. Uniqueness and consistency tests identify these conflicts for investigation.

### 4.5 Validation and analytical semantics

The analytical transformation layer distinguishes:

- Scheduled events.
- Observed events.
- Missing observations.
- Potentially implausible timestamps.
- Validated delay measurements.
- Unsampled dates.

Original measurements are preserved alongside derived validity indicators.

Journey-level facts are constructed using the defined origin and destination station calls rather than assuming that the first and last observations of a complete train service correspond to the monitored corridor.

Analytical marts use shared metric definitions to maintain consistency across corridor-level, daily and hourly aggregations.

### 4.6 Materialisation strategy

Staging and intermediate models are implemented as views, while core facts, dimensions and analytical marts are materialised as tables.

This balances transformation transparency with efficient application queries.

Precomputed marts allow the dashboard to retrieve commonly required performance statistics without repeatedly scanning the complete historical dataset.

The trade-off is that new analytical dimensions or arbitrary date-range aggregates may require additional queries against the underlying facts.

## 5. Machine learning architecture

### 5.1 Prediction objective

The initial prediction objective is to estimate:

\[
P(D_{\mathrm{destination}} \geq 10 \mid \mathbf{x}_t)
\]

where:

- \(D_{\mathrm{destination}}\) is the eventual destination arrival delay in minutes.
- \(\mathbf{x}_t\) represents information available at a departure observation during the journey.

The model estimates a probability rather than directly predicting the number of minutes of destination delay.

### 5.2 Historical training observations

A completed historical service can generate multiple prediction observations.

Each observation represents the state of the journey immediately after departure from a calling point between the monitored origin and destination.

Services without a known destination arrival delay cannot generate labelled training observations.

```mermaid
flowchart LR
    Origin[Origin departure]
    StopA[Intermediate departure A]
    StopB[Intermediate departure B]
    Destination[Destination arrival]

    Origin --> StopA
    StopA --> StopB
    StopB --> Destination

    Origin --> Features1[Feature vector 1]
    StopA --> Features2[Feature vector 2]
    StopB --> Features3[Feature vector 3]

    Destination --> Target[Shared destination outcome]

    Features1 --> Training[Training observations]
    Features2 --> Training
    Features3 --> Training
    Target --> Training
```

Multiple observations from the same service share the eventual destination outcome. They should therefore not be treated as statistically independent when designing validation procedures.

### 5.3 Feature generation

The baseline V1 feature set comprises:

| Feature | Definition |
|---|---|
| `departure_delay_min` | Actual departure time minus scheduled departure time |
| `scheduled_minutes_remaining` | Scheduled destination arrival minus scheduled departure at the observation location |
| `stops_remaining` | Number of passenger calling points remaining until the destination |
| `scheduled_hour` | Scheduled departure hour, including fractional minutes |
| `location` | Observation station identifier in CRS representation |

Historical feature generation additionally supports experimental features describing changes in departure delay and rates of delay accumulation or recovery.

These experimental features are available for model development but are not all part of the deployed baseline feature set.

### 5.4 Training-serving consistency

Historical and live feature generation are implemented within `features/delay_features.py`.

The live feature definitions intentionally mirror those used for historical HSP observations.

Historical observations use structured timestamps and station sequences. Live observations use accumulated Darwin service state, passenger calling points and service-date-relative times.

TIPLOC identifiers from Darwin are mapped to CRS identifiers to maintain compatibility with historical categorical features.

The two feature-generation pathways currently contain separate calculation logic. Their semantic consistency is a design objective rather than a guarantee that every exceptional input is handled identically.

Future development will strengthen this boundary through explicit feature parity tests and shared calculation functions where appropriate.

### 5.5 Model training and evaluation

The modelling layer separates training, evaluation and inference.

| Module | Responsibility |
|---|---|
| `models/train.py` | Baseline model training and artifact creation |
| `models/evaluation.py` | Feature-set comparison and statistical evaluation |
| `models/predict.py` | Model loading and probability inference |
| `models/live_engine.py` | Stateful application of models to live observations |

The evaluation framework supports configurable estimators and feature sets within scikit-learn pipelines.

Preprocessing includes median imputation of numerical features and one-hot encoding of categorical features, with support for previously unseen categories.

Evaluation currently includes:

- ROC AUC, measuring discrimination between late and non-late journeys.
- Brier score, measuring the squared error of predicted probabilities.
- Comparative evaluation of alternative feature sets.
- Service-level bootstrap resampling of evaluation metrics.

### 5.6 Service-level bootstrap

Prediction observations within a service are dependent because they share the same destination outcome and describe successive stages of the same journey.

The bootstrap implementation therefore resamples service identifiers with replacement and includes all observations belonging to each selected service.

For a bootstrap sample containing selected services \(s_1,\ldots,s_N\), the evaluation dataset is:

\[
\mathcal{D}^{*}
=
\bigcup_{i=1}^{N}\mathcal{D}_{s_i}
\]

where the union represents concatenation with multiplicity, so that a service selected more than once contributes its observations more than once.

ROC AUC and Brier score are recalculated for each bootstrap sample.

Samples containing only one target class are excluded because ROC AUC is undefined in that case.

The resulting empirical metric distributions can be used to estimate uncertainty while preserving within-service dependence.

This does not account for all possible dependence between services, such as multiple trains affected by the same network disruption.

### 5.7 Model artifacts and selection

Trained scikit-learn models are stored as local model artifacts.

Artifacts trained using actual railway observations are maintained separately from the source repository.

The training implementation and synthetic model training fixtures support testing of the modelling and inference pathways without distributing the original training data or trained railway models.

The live prediction engine accepts a mapping of model names to loaded estimators.

The current corridor configuration supports:

| Corridor | Model selection |
|---|---|
| Cambridge to London King's Cross | Cambridge |
| Edinburgh to York | York |
| Peterborough to York | York |
| York to Peterborough | Peterborough |

Multiple corridors can share a destination-oriented model.

This avoids requiring a separately trained model for every possible origin-destination pair, although the suitability of sharing models must ultimately be established through evaluation.

## 6. Live processing architecture

### 6.1 Component boundaries

The live processing pathway separates external message transport from railway state management and machine learning inference.

| Component | Responsibility |
|---|---|
| `api/live_service.py` | Kafka consumer lifecycle and orchestration |
| `data/darwin_parser.py` | Normalisation of incoming Darwin messages |
| `data/darwin_state.py` | Accumulation and reconciliation of service state |
| `data/location_reference.py` | Railway location identifier mapping |
| `features/delay_features.py` | Live model feature generation |
| `models/live_engine.py` | Corridor matching, prediction generation and state retention |
| `api/prediction_store.py` | Persistent prediction and outcome storage |

The prediction engine consumes parsed Python dictionaries rather than Kafka messages directly.

This allows core inference and state-management behaviour to be tested independently of external railway infrastructure.

### 6.2 Incremental service state

Darwin Train Status messages contain incremental information rather than necessarily providing a complete description of a service.

`DarwinServiceState` maintains an accumulated representation of each service, indexed by RID at the engine level.

A schedule establishes the ordered passenger route and timetable. Subsequent Train Status messages update the accumulated location information.

Missing fields in incremental updates do not overwrite previously received values.

Train Status information may arrive before the corresponding complete schedule. When the schedule subsequently arrives, previously accumulated live information is merged into matching scheduled locations.

The complete schedule provides the route baseline, while subsequent updates can introduce additional location information.

### 6.3 Location matching

Locations are maintained as an ordered list rather than a dictionary keyed solely by TIPLOC.

This is necessary because a train service may visit the same railway location more than once.

When a TIPLOC occurs only once, it can be used directly to identify the relevant location visit.

When it occurs multiple times, scheduled and working timetable fields are used to distinguish visits.

The matching function examines candidate visits in route order. A candidate is considered compatible when at least one identifying timetable field is available in both records and all comparable fields agree.

The current implementation returns the first compatible candidate. It returns no match if none of the candidates satisfy these criteria.

The implementation does not explicitly establish that a compatible candidate is unique. Sparse updates with insufficient distinguishing information may therefore remain ambiguous.

Unmatched Train Status locations may be appended to the accumulated state.

Passenger calling points are distinguished from working-pass-only locations through the presence of public scheduled arrival or departure times.

### 6.4 Corridor matching

For each configured corridor, the prediction engine identifies:

1. The first passenger calling point matching the configured origin.
2. The first subsequent calling point matching the configured destination.
3. The ordered route segment between those locations.

A service may match more than one configured corridor.

Predictions are generated only for departure observations before the monitored destination.

### 6.5 Prediction generation

Both schedule messages and Train Status messages can trigger an evaluation of the current service state.

The engine identifies eligible observations with actual departure times, constructs the corresponding feature vectors and invokes the selected model.

```mermaid
sequenceDiagram
    participant D as Darwin feed
    participant W as Live worker
    participant P as Message parser
    participant E as Prediction engine
    participant S as Service state
    participant F as Feature generation
    participant M as Trained model
    participant DB as Prediction store

    D->>W: Schedule or Train Status message
    W->>P: Parse message
    P-->>W: Normalised message
    W->>E: Process parsed message
    E->>S: Apply schedule or update
    S-->>E: Accumulated service state

    loop Eligible unpredicted departures
        E->>F: Construct observation features
        F-->>E: Feature vector
        E->>M: Estimate late arrival probability
        M-->>E: Probability
    end

    E-->>W: Newly generated predictions
    W->>DB: Record predictions and available outcomes
```

A schedule arriving after earlier departure observations can therefore enable predictions that could not previously be constructed.

The prediction engine maintains warnings for observations that cannot be converted into valid feature vectors.

Failed feature construction does not mark the observation as successfully predicted, allowing a later update to make prediction possible.

### 6.6 Prediction identity

The current in-memory prediction identity is:

```text
(RID, observation TIPLOC, destination TIPLOC)
```

A successfully predicted observation is not predicted again when subsequent messages repeat the same information.

The latest prediction is indexed separately by:

```text
(RID, destination TIPLOC)
```

This design supports destination-specific prediction histories and avoids repeated inference for the same departure observation.

The latest prediction currently represents the most recently generated prediction, rather than necessarily the observation furthest along the journey.

Prediction identity does not include the corridor origin. This is appropriate for the initial destination-oriented inference design but requires further consideration when exposing multiple overlapping corridor memberships.

### 6.7 Prediction snapshots

Each generated prediction contains:

- Railway service identifiers.
- Service date.
- Corridor and endpoint information.
- Observation location.
- Predicted probability.
- Feature values.
- A snapshot of the corridor route.

The route snapshot records the information associated with the prediction when it was generated.

Current journey status is subsequently determined using the evolving service state rather than assuming that the original prediction snapshot remains current.

### 6.8 State retention

Continuous message processing requires a mechanism to prevent unbounded accumulation of historical service state.

The prediction engine provides service-date-based pruning.

With the default retention setting of two days, a service dated \(D\) becomes eligible for removal at the beginning of \(D+3\), using UTC calendar dates.

Pruning removes associated:

- Accumulated service state.
- Prediction deduplication keys.
- Warning deduplication keys.
- Latest prediction references.
- In-memory prediction history.

The warning list is also bounded during pruning.

Service dates are obtained from accumulated service metadata where available, with the RID providing a fallback.

Services without identifiable dates are reported but are not automatically expired by the current policy.

Persistent SQLite records are not deleted by in-memory pruning.

## 7. Operational persistence

### 7.1 Storage technology

SQLite provides lightweight transactional storage for generated predictions and observed destination outcomes.

The operational database is separate from the historical DuckDB warehouse.

The two databases serve different workloads:

| SQLite | DuckDB |
|---|---|
| Incremental operational writes | Batch analytical transformations |
| Prediction and outcome persistence | Historical facts and aggregated marts |
| Short transactions | Analytical scans and aggregations |
| Row-oriented operational access | Column-oriented analytical access |

SQLite uses write-ahead logging and a single-writer design.

### 7.2 Persistent data model

```mermaid
erDiagram
    OUTCOMES ||--o{ PREDICTIONS : "logical outcome association"

    PREDICTIONS {
        string rid PK
        string destination PK
        string observation PK
        string created_at
        float probability
        string payload
    }

    OUTCOMES {
        string rid PK
        string destination PK
        int arrival_delay_min
        int late_10min
        string updated_at
    }
```

The diagram represents a logical relationship rather than an enforced database foreign key.

Predictions can exist before an associated outcome is available.

The prediction table stores one record per service, destination and observation location.

The outcome table stores one record per service and destination.

### 7.3 Prediction preservation

Predictions are inserted using conflict-ignore semantics.

If a prediction with the same persistent key already exists, the existing record is preserved.

This supports the preservation of the first recorded prediction rather than replacing it with a prediction generated after additional journey information becomes available.

The stored JSON payload retains the prediction features and route snapshot.

The creation timestamp records when the prediction was persisted, not necessarily when the underlying railway observation occurred.

### 7.4 Outcome reconciliation

Destination outcomes are derived from the current accumulated service state.

The journey status can be classified as:

| Status | Interpretation |
|---|---|
| Active | An origin departure has been observed and the destination arrival has not yet been observed |
| Completed | A destination arrival has been observed and a valid delay can be calculated |
| Unknown | Insufficient or potentially invalid information is available |

Outcome delay calculation includes ordinary midnight rollover handling and rejects values outside the currently configured plausible range of −120 to 360 minutes.

Valid outcomes are inserted or updated using the service and destination key.

This allows corrected destination arrival information to update the recorded outcome while preserving the original prediction records.

### 7.5 Prospective evaluation

The persistent prediction and outcome tables provide the foundation for evaluating model performance on live railway data.

They allow multiple prediction observations to be associated with a subsequently observed destination outcome.

However, the existence of persistent prediction snapshots does not by itself guarantee prospective evaluation.

Future evaluation workflows must verify that:

- The prediction was generated before the destination outcome became available.
- Delayed or replayed messages have not introduced retrospective predictions.
- The applicable model version is identifiable.
- Missing outcomes are handled explicitly.
- Dependence between observations from the same service is respected.

## 8. API architecture

### 8.1 Application entry points

RailPulse currently provides two FastAPI entry points.

`api/app.py` provides the original standalone model prediction interface.

`api/live_app.py` provides the integrated application supporting live service monitoring and historical analytics.

The integrated application uses an application factory to support dependency injection and independent testing of application components.

### 8.2 Historical repository

Historical database access is encapsulated in `HistoricalRepository`.

The repository is responsible for:

- Resolving the analytical database location.
- Opening read-only DuckDB connections.
- Validating corridor identifiers.
- Executing parameterised queries.
- Returning application-compatible records.
- Reporting unavailable database conditions.

Connections are opened for individual queries rather than maintaining a long-lived application connection.

The historical router handles HTTP-specific concerns, including request validation, response construction and translation of repository errors into appropriate HTTP responses.

### 8.3 API endpoints

| Endpoint | Responsibility |
|---|---|
| `/health` | Operational service and processing information |
| `/services` | Available live service snapshots |
| `/services/{rid}` | Individual service information |
| `/historical/corridors` | Corridor metadata and historical availability |
| `/historical/performance` | Overall corridor performance |
| `/historical/daily` | Daily performance statistics |
| `/historical/hourly` | Scheduled departure hour performance |
| `/historical/coverage` | Calendar-based historical data coverage |

The daily and coverage endpoints support inclusive date-range filtering.

Overall and hourly performance endpoints currently describe the full available corridor sample.

Invalid date ranges and unknown corridor identifiers are distinguished from unavailable analytical database conditions.

### 8.4 Application lifecycle

```mermaid
flowchart TD
    Startup[FastAPI startup]
    Mode{Live operation enabled?}
    Worker[Start live worker]
    Historical[Historical-only operation]
    Ready[Application available]
    Shutdown[Application shutdown]
    Cleanup[Stop live worker and release resources]

    Startup --> Mode
    Mode -->|Yes| Worker
    Mode -->|No| Historical
    Worker --> Ready
    Historical --> Ready
    Ready --> Shutdown
    Shutdown --> Cleanup
```

The live worker operates independently of incoming HTTP requests.

Historical database access is independent of live message processing.

The application is currently designed around a single-process live deployment. Running multiple application workers would require additional coordination of Kafka consumption, in-memory service state and operational database writes.

## 9. Frontend architecture

The frontend is implemented using React, TypeScript and Vite, with Recharts providing analytical visualisations.

```mermaid
flowchart TD
    App[App.tsx]
    Footer[AppFooter]
    Live[LiveDashboard]
    Historical[HistoricalDashboard]
    Trends[HistoricalTrends]
    Hourly[HourlyOutcomesChart]
    Delay[DailyDelayChart]
    Coverage[DailyCoverageChart]
    Calendar[CoverageCalendar]
    LiveAPI[Live API client]
    HistoricalAPI[Historical API client]
    Backend[FastAPI]

    App --> Live
    App --> Historical
    App --> Footer

    Live --> LiveAPI

    Historical --> HistoricalAPI
    Historical --> Hourly
    Historical --> Trends

    Trends --> HistoricalAPI
    Trends --> Delay
    Trends --> Coverage
    Trends --> Calendar

    LiveAPI --> Backend
    HistoricalAPI --> Backend
```

### 9.1 Live dashboard

The live dashboard periodically retrieves service snapshots and operational information.

Users can select monitored corridors and individual train services to inspect current predictions and calling-point information.

The dashboard does not connect directly to Kafka or execute machine learning models in the browser.

### 9.2 Historical dashboard

The historical dashboard retrieves analytical metrics from the historical API.

It provides:

- Corridor selection.
- Summary performance metrics.
- Arrival outcome distributions.
- Hourly performance visualisation.
- Daily delay trends.
- Daily observation coverage.
- Interactive historical coverage calendars.
- Date-range selection for temporal analysis.

Analytical calculations are primarily performed within the warehouse. The frontend is responsible for presentation and selected derived display values.

Missing values are represented explicitly rather than converted into zero delay or successful arrival observations.

### 9.3 Loading and component separation

The live and historical dashboards are maintained as separate React components.

Lazy loading separates the historical charting dependencies from the initial application bundle.

This reduces the amount of JavaScript required for users accessing the live dashboard without opening historical analytics.

Separate API client modules provide typed interfaces between frontend components and backend responses.

During development, Vite proxies API requests to the FastAPI backend.

### 9.4 Shared attribution and limitations

The shared `AppFooter` component provides consistent data attribution and explanatory information across the live and historical dashboards.

It includes:

- Data source attribution.
- Historical analytical methodology.
- Experimental prediction limitations.
- Accuracy and completeness disclaimers.
- A distinction between licensed and synthetic data presentation.

The component accepts a data mode indicating whether the displayed information originates from licensed railway observations or independently generated synthetic data.

The current application configuration uses the licensed data presentation.

The footer is a presentation component. It does not determine the provenance of backend data or enforce access restrictions.

## 10. Deployment modes

### 10.1 Historical-only operation

Historical-only operation requires:

- A populated DuckDB analytical warehouse.
- The Python application environment.
- The frontend application.

It does not require a live Darwin connection or trained model artifacts.

```mermaid
flowchart LR
    Warehouse[(DuckDB)] --> API[FastAPI]
    API --> Frontend[React frontend]
    Frontend --> Historical[Historical dashboard]
```

This mode provides a lower-infrastructure deployment option for demonstrating historical analytical capabilities.

### 10.2 Integrated live operation

Integrated operation additionally requires:

- Darwin feed credentials.
- Trained model artifacts.
- A running live processing worker.
- Operational SQLite storage.

```mermaid
flowchart LR
    Darwin[Darwin feed] --> Worker[Live worker]
    Models[Model artifacts] --> Worker
    Worker --> SQLite[(SQLite)]
    Worker --> API[FastAPI]
    Warehouse[(DuckDB)] --> API
    API --> Frontend[React frontend]
```

Historical analytics and live predictions are served through the same integrated application.

### 10.3 Environment isolation

Separate Python virtual environments are maintained for:

- The application, machine learning and live processing dependencies.
- dbt and analytical warehouse development.

This reduces dependency conflicts and allows analytical builds to be developed independently of application execution.

The frontend has its own Node.js dependency environment and lockfile.

### 10.4 Execution mode, data mode and access policy

The deployment architecture distinguishes three separate concerns.

| Concern | Responsibility |
|---|---|
| Execution mode | Determines whether continuous live processing is enabled |
| Data mode | Determines whether the application uses licensed railway observations or independently generated synthetic data |
| Access policy | Determines which information may be delivered to a particular requester |

Historical-only operation is an execution mode rather than a statement about the permitted distribution of the underlying data.

Similarly, selecting synthetic attribution in the frontend does not establish that the backend is serving synthetic data.

The current application supports historical-only and integrated live execution modes. Independently generated synthetic datasets are already used for automated analytical validation.

A dedicated public synthetic demonstration deployment and server-enforced access policies remain planned developments.

### 10.5 Planned licensed data access controls

Public deployment will require explicit separation between independently generated synthetic information and licensed railway information.

The intended architecture will support:

- Independent synthetic and licensed data environments.
- Server-side enforcement of applicable territorial restrictions.
- Recipient authorisation where required by the applicable agreements.
- Consistent access decisions across API endpoints and other data-bearing resources.
- Protection against direct access that bypasses the intended policy enforcement boundary.
- Appropriate handling of cached responses and derived analytical outputs.
- Frontend capability discovery reflecting the information available to the current requester.

The frontend will communicate access decisions but will not be the authoritative enforcement mechanism.

Territorial controls alone do not establish that all recipient and redistribution requirements have been satisfied.

The precise deployment architecture will be developed and validated before licensed railway information is made publicly accessible.

See the [data sources, licensing and publication policy](data_sources_and_licensing.md) for the current publication principles and outstanding licensing considerations.

## 11. Testing and validation architecture

RailPulse uses complementary validation mechanisms across the processing layers.

| Layer | Validation mechanism |
|---|---|
| Historical collection | Python unit tests |
| Darwin message parsing | Parser tests |
| Service state | Incremental update and schedule reconciliation tests |
| Feature generation | Historical and live feature tests |
| Live inference | Prediction and state cleanup tests |
| Operational persistence | Prediction and outcome storage tests |
| Analytical transformations | dbt schema and custom data tests |
| Analytical integration | Synthetic source datasets and end-to-end warehouse assertions |
| Historical repository | Synthetic database integration tests |
| HTTP API | FastAPI endpoint tests |
| Frontend | TypeScript compilation, ESLint and production build |
| Dependency security | npm dependency audit |
| Repository security | Automated Git history secret scanning using Gitleaks |

Synthetic analytical database fixtures allow historical repository and API behaviour to be tested without requiring the complete historical railway dataset.

The separation of external transport, state management, inference and persistence allows individual behaviours to be tested without a live Darwin connection.

### 11.1 Continuous integration

Five independent GitHub Actions workflows provide automated validation in clean environments.

| Workflow | Responsibility |
|---|---|
| Python CI | Application dependency validation, source syntax and automated Python tests |
| Analytics CI | Synthetic dataset generation, dbt builds, data tests and analytical integration tests |
| Frontend CI | Dependency auditing, linting, TypeScript compilation and production build |
| Security CI | Automated secret scanning across Git history |
| Notebook CI | Notebook schema validation, structural publication checks and heuristic source-content auditing |

The workflows operate without railway API credentials, production databases or trained railway model artifacts.

This allows application behaviour and analytical transformations to be validated independently of licensed railway data.

Automated secret scanning provides an additional safeguard but does not replace manual publication review or verification of data provenance.

### 11.2 Synthetic analytical validation

The analytical integration workflow generates an independent synthetic source dataset with explicitly defined expected outcomes.

The dataset includes cases covering:

- Overlapping service and corridor memberships.
- Duplicate source observations.
- Missing arrival and departure observations.
- Implausible delay measurements.
- Delay classification threshold boundaries.
- Overnight journeys.
- Unsampled calendar dates.
- Configured corridors without observations.

The complete dbt transformation pipeline is executed against these inputs.

Subsequent integration tests verify station-call facts, corridor journey construction, statistical denominators, performance metrics and calendar coverage.

This complements dbt structural and consistency tests by checking calculated results against independently specified expectations.

Synthetic analytical validation does not establish the statistical representativeness of actual railway observations or the predictive performance of models trained on them.

## 12. Architectural trade-offs and future development

The current architecture prioritises simplicity, reproducibility and low infrastructure overhead.

Technology choices are intended to be proportionate to the current application scale rather than anticipating distributed infrastructure requirements prematurely.

| Current design | Rationale | Potential evolution |
|---|---|---|
| Local Parquet storage | Portable and efficient historical storage | Object storage and partitioned datasets |
| DuckDB warehouse | Embedded analytical processing | Independently published analytical database snapshots or distributed query infrastructure |
| SQLite operational store | Simple transactional persistence | PostgreSQL or another multi-writer database |
| In-memory service state | Low-latency state access | Persistent state recovery or distributed state management |
| Single live worker | Simple ownership of mutable state | Partitioned processing and independently deployed workers |
| Precomputed analytical marts | Efficient and consistent dashboard queries | Dynamic aggregation and additional analytical dimensions |
| Baseline probability models | Interpretable reference performance | More sophisticated models justified through evaluation |
| Local model artifacts | Simple model deployment | Versioned model registry and reproducible artifact publication |
| Separate development environments | Dependency isolation | Containerised and automated deployment |

### 12.1 Temporal correctness

Live feature generation currently assumes that relevant scheduled and actual times occur on the same service date.

This is suitable for the initial daytime corridors but is not sufficient for general overnight railway operations.

Historical timestamp reconstruction, live feature generation and outcome validation should ultimately use consistent temporal semantics.

### 12.2 Prediction ordering and identity

The current engine generates one successful prediction per service, observation location and destination.

Future development should distinguish between:

- The first prediction generated for an observation.
- Revised predictions following corrected railway information.
- The latest prediction in processing order.
- The prediction corresponding to the furthest observed journey stage.

Prediction identity and corridor membership should also be considered separately when supporting overlapping corridors.

Repeated visits to the same railway location introduce additional challenges for both service-state reconciliation and prediction identity.

Future location matching should distinguish between unique matches, unmatched locations and ambiguous matches. An ambiguous update should not automatically be treated as a new location visit.

Explicit location-visit identifiers and improved handling of sparse timetable information may provide a more robust foundation for general railway routes.

### 12.3 Model monitoring

Persistent prediction and outcome storage enables future development of:

- Prospective probability evaluation.
- Performance by journey stage.
- Probability calibration assessment.
- Model comparison against simple baselines.
- Monitoring of feature and outcome distributions.
- Evaluation by corridor and operating conditions.

Additional event-time and model-version metadata will strengthen the reproducibility of this evaluation.

### 12.4 Warehouse publication

The analytical warehouse is currently built locally and accessed by the application through read-only connections.

A public deployment will require a controlled process for publishing refreshed analytical data without exposing partially built models or conflicting database access.

Building and validating a replacement warehouse before publication is one possible approach.

### 12.5 Natural language analytical access

A future natural language interface could use the historical repository and validated analytical models as controlled sources of railway performance information.

The existing analytical layer provides explicit metric definitions, data grains and observation coverage information.

These characteristics are important for enabling language-model-assisted analysis without losing the statistical context of the underlying data.

### 12.6 Data publication and deployment boundaries

The source repository, synthetic demonstration environment and licensed railway data environments have different publication requirements.

Future deployment work will establish explicit boundaries between these environments, including controlled analytical warehouse publication and appropriate request-level access decisions.

Access restrictions will need to apply consistently to raw observations, analytical outputs, prediction results and future language-model-assisted interfaces where applicable.

The software architecture must support these requirements without unnecessarily coupling data acquisition, analytical processing and application presentation.

### 12.7 Scientific research programme

The architectural separation of historical observations, analytical transformations, feature generation, model evaluation and operational inference supports a broader scientific research programme.

Planned investigations include:

- Reproducible historical training and evaluation datasets.
- Point-in-time correctness of predictive features.
- Prediction performance as a function of journey stage.
- Population shift and informative missingness.
- Corridor-specific and shared model generalisation.
- Spatio-temporal network feature engineering.
- Probability calibration and operational monitoring.
- Probabilistic modelling of future delay accumulation.

The [scientific research roadmap](research_roadmap.md) describes these investigations and their proposed evaluation methodologies in greater detail.

## 13. Summary

RailPulse demonstrates an integrated architecture spanning historical data engineering, analytical modelling, machine learning and real-time application development.

Its principal architectural distinction is the separation of reproducible historical analytical workloads from incremental live railway processing, while maintaining shared railway concepts and consistent intended feature semantics.

The architecture provides a foundation for independent historical deployment, expanded model evaluation, operational monitoring and future natural language analytical capabilities.
