# RailPulse – Exploratory research and model development

## Overview

The notebooks in this directory document the scientific and technical investigation underlying RailPulse.

The research progresses from initial exploration of railway movement data through data quality assessment, supervised learning, operational model evaluation and the investigation of spatio-temporal network features.

A central research objective is to understand how railway delays evolve during a journey and whether observations from other trains can improve predictions of delays that have not yet occurred.

The notebooks complement the reusable software implementation in `src/railpulse/` and the validated analytical warehouse in `analytics/`.

## Research progression

| Notebook | Research focus |
|---|---|
| `01_rdm_explore.ipynb` | Initial exploration of the Rail Data Marketplace and Historical Service Performance API |
| `02_explore_hsp.ipynb` | Historical movement observations, timestamp reconstruction and data quality |
| `03_build_training_data.ipynb` | Construction of supervised learning datasets and journey-level prediction features |
| `04_historical_data_quality_check.ipynb` | Observation completeness, missing outcomes and potential selection bias |
| `05_model_development.ipynb` | Feature engineering, model comparison, temporal validation and probability calibration |
| `06_live_prediction_validation.ipynb` | Operational prediction evaluation, temporal validity and spatial delay accumulation |
| `07_network_delay_features.ipynb` | Preceding-train observations, network feature engineering and future delay accumulation |
| `A_test_EDB_YRK_capture.ipynb` | Extension to East Coast Main Line corridors, temporal generalisation and distribution shift |

## Scientific methodology

### Data quality and uncertainty

Railway movement observations may be incomplete or contain timestamp inconsistencies.

Missing observations are distinguished from confirmed operational outcomes. In particular, the absence of a recorded destination arrival does not necessarily establish that a train was cancelled or failed to complete its journey.

The research investigates the implications of observation availability for both statistical analysis and supervised learning.

### Probabilistic delay prediction

The initial prediction problem is formulated as a binary classification task: whether a train will arrive at its requested destination at least ten minutes late.

The baseline model uses logistic regression with features describing:

- Current departure delay.
- Scheduled journey time remaining.
- Number of remaining calling points.
- Scheduled departure hour.
- Current location.

Supervised training and evaluation require a usable recorded destination arrival outcome.

The research considers both predictive discrimination and the accuracy of predicted probabilities.

### Temporal evaluation and statistical dependence

Training, validation and test populations are separated chronologically.

Individual services contribute multiple prediction observations, introducing statistical dependence between observations belonging to the same train.

The notebooks investigate service-level bootstrap resampling, probability calibration and predictive performance at different stages of a journey.

Further development will consider consistent prediction horizons, service-level weighting and dependence between trains operating under shared network conditions.

### Operational prediction validity

Evaluating predictions generated from live railway information requires careful consideration of when information became available.

A prediction generated after its target outcome is known does not provide a valid prospective assessment of predictive performance.

The operational evaluation therefore investigates prediction timing, reporting latency and the limitations of reconstructing event timestamps from available observations.

### Spatio-temporal network modelling

A key extension to the baseline prediction approach is the investigation of recent observations from preceding trains.

Rather than relying exclusively on the current state of the target train, network features aim to represent conditions along its remaining route.

The research considers:

- Delay accumulation between railway calling points.
- Temporal and spatial matching of observations from different trains.
- Information availability at prediction time.
- Network observation coverage and freshness.
- The potential contribution of network conditions to early-journey predictions.

This provides a foundation for investigating more sophisticated representations of railway disruption as a spatially and temporally evolving process.

## Relationship to the production implementation

The notebooks document successive stages of exploratory research and should not be regarded as the production data processing pipeline.

Reusable functionality has progressively been incorporated into the RailPulse Python package:

| Package | Responsibility |
|---|---|
| `railpulse.data` | Data ingestion, parsing and service state |
| `railpulse.pipelines` | Historical data collection and dataset construction |
| `railpulse.features` | Prediction feature engineering |
| `railpulse.models` | Model training, evaluation and inference |
| `railpulse.api` | Historical analytics and operational prediction services |

The dbt and DuckDB analytical warehouse provides a subsequent development of the historical data processing methodology, including explicit observation-status classifications, dimensional modelling and automated data quality validation.

Future research should increasingly build on these validated analytical foundations.

## Automated publication validation

The repository includes a dedicated Notebook CI workflow that
validates the public notebooks without executing their code or
accessing operational railway datasets.

The workflow checks notebook schema validity, retained execution
outputs, execution counts, attachments and permitted metadata.

It also reports potential source-content issues using heuristic
checks for railway service identifiers, personal filesystem paths,
credential literals and potentially sensitive empirical content.

Structural publication violations cause validation to fail.
Potential source-content findings require manual interpretation.

The same audit can be reproduced locally from the repository root:

    python -m pip install -r requirements-dev.txt

    python scripts/audit_public_notebooks.py \
        --notebook-dir notebooks

This validation complements, rather than replaces, manual review
of notebook source code, scientific interpretation and applicable
data publication permissions.

A successful publication audit does not establish that every
notebook can be executed successfully from beginning to end.
Notebook execution and scientific reproducibility are separate
validation objectives.

## Reproducibility

These notebooks are retained as a record of the research methodology and its evolution.

They were developed iteratively and may depend on intermediate datasets, locally collected railway observations or trained model artefacts.

They have not all been re-executed against the current software implementation and should not be assumed to run sequentially from a fresh repository checkout without additional preparation.

### Python environment

The notebooks use the main RailPulse Python environment rather than the separate dbt environment.

From the repository root:

```bash
source rpvenv/bin/activate

python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

A compatible Jupyter environment and any additional notebook-specific analysis dependencies are also required.

### Railway data access

Historical and live railway data are accessed through the Rail Data Marketplace.

Running analyses against actual railway observations requires appropriate data access permissions, credentials and compliance with the applicable data licences.

Credentials must be supplied through environment variables and must not be embedded in notebook source.

The repository does not include the original railway datasets, operational databases or trained model artefacts.

Synthetic analytical datasets and automated tests are provided separately within the project.

## Publication and research outputs

The public notebook collection contains source code and methodological documentation without saved execution outputs.

Original research outputs, figures and detailed empirical findings are maintained separately from the public source repository.

The removal of outputs is intended to support responsible publication and compliance with applicable railway data access and redistribution requirements.

Notebook source and structure have been validated independently following the preparation of the public collection.

## Further documentation

- [Main project README](../README.md)
- [System architecture](../docs/architecture.md)
- [Historical analytical methodology](../docs/historical_analytics.md)
- [Development environment](../docs/development.md)
- [Analytical warehouse](../analytics/README.md)