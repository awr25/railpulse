# RailPulse – Scientific research roadmap

## 1. Research vision

RailPulse investigates the evolution and predictability of railway delays using historical and real-time railway movement observations.

The initial implementation estimates the probability of a train arriving at its destination at least ten minutes late, using information about its current state and remaining journey.

The longer-term research objective is to investigate how observations from multiple trains can be combined to infer evolving railway network conditions and improve predictions of delays that have not yet occurred.

The railway network provides an interesting example of a complex spatio-temporal system characterised by:

- Irregularly distributed observations.
- Incomplete and potentially inconsistent measurements.
- Shared infrastructure and dependencies between services.
- Changing operational conditions.
- Spatially and temporally correlated disruption.
- Uncertainty in both the current network state and its future evolution.

RailPulse provides an experimental platform for investigating these challenges through statistical modelling, machine learning, spatial analysis and scalable data processing.

## 2. Principal research questions

The research programme addresses five overarching questions.

| Theme | Research question |
|---|---|
| Statistical foundations | How representative are the available observations and supervised learning populations? |
| Prediction horizon | How much useful advance warning of destination lateness can be provided at different stages of a journey? |
| Model generalisation | How transferable are predictive relationships between corridors, service populations and operating conditions? |
| Spatio-temporal modelling | Can observations from other trains reveal evolving downstream disruption before it affects the target train? |
| Operational machine learning | How can predictive validity, probability calibration and reliability be maintained in a live system? |

These questions are interrelated. Improvements in model complexity alone may provide limited benefit if the available predictors contain insufficient information, the evaluation population is unrepresentative or the timing of observations is incorrectly represented.

## 3. Existing research and technical foundations

The existing RailPulse implementation provides:

- Historical railway movement data ingestion and parsing.
- Explicit data quality and observation-status classifications.
- A dimensional analytical warehouse using dbt and DuckDB.
- Historical corridor performance and observation coverage analytics.
- Baseline probabilistic destination lateness models.
- Chronological model training and evaluation.
- Real-time railway service state management.
- Operational prediction generation and persistence.
- Recording of completed journey outcomes.
- Exploratory operational prediction evaluation.
- Exploratory construction of preceding-train network features.

These capabilities provide the foundations for a more systematic scientific investigation.

The following work packages describe proposed research and development. They do not imply that the associated methods have already been implemented or their predictive value demonstrated.

## 4. Statistical foundations

### H1 – Reproducible training and evaluation datasets

Develop validated and reproducible supervised learning datasets using the historical analytical warehouse.

The datasets should explicitly represent:

- Individual railway services.
- Requested origin and destination corridors.
- Prediction observation locations.
- Observation and prediction timestamps.
- Available predictor information.
- Destination outcome availability.
- Data quality and exclusion criteria.
- Training, validation and test population membership.

Dataset construction should be reproducible from versioned source data, transformation definitions and configuration.

Where appropriate, reusable feature engineering should be incorporated into the analytical warehouse or shared Python processing modules.

#### Research outputs

- Documented training and evaluation dataset definitions.
- Automated dataset integrity tests.
- Population and feature coverage summaries.
- Reproducible temporal evaluation partitions.

### H2 – Point-in-time correctness

Establish a consistent representation of the time at which information becomes available to the prediction system.

Distinguish between:

- Physical event time.
- Source observation time.
- Message ingestion time.
- Feature availability time.
- Model inference time.
- Prediction persistence time.
- Destination outcome availability time.

A predictor should only use information available at the intended prediction time.

Operational evaluation should verify that predictions precede their target outcomes.

Historical network feature construction should use equivalent temporal validity rules, with explicit assumptions where actual information availability timestamps are unavailable.

#### Research outputs

- Consistent timestamp and time-zone conventions.
- Point-in-time feature validation tests.
- Operational latency distributions.
- Explicit identification of retrospective predictions.
- Documented limitations of historical replay experiments.

### H3 – Prediction horizon and baseline performance

Investigate predictive performance as a function of the amount of journey remaining.

The baseline evaluation should include:

- Historical outcome prevalence.
- Persistence of the current departure delay.
- A probabilistic model using current departure delay alone.
- The existing multivariate logistic regression model.

Predictions should be compared at consistent operationally meaningful horizons, including origin departure and selected remaining journey-time intervals.

For example:

- More than 120 minutes remaining.
- 60–120 minutes remaining.
- 30–60 minutes remaining.
- 15–30 minutes remaining.
- Less than 15 minutes remaining.

The precise horizon definitions should be adapted to the available journey lengths and evaluation sample sizes.

Where possible, comparisons should use matched service populations to distinguish genuine changes in predictive information from changes in the evaluated population.

#### Research outputs

- Predictive discrimination as a function of prediction horizon.
- Brier score and Brier skill score as a function of prediction horizon.
- Horizon-specific probability calibration.
- Service and observation coverage at each horizon.
- Comparison of model performance with simple operational baselines.

### H4 – Missing outcomes and population shift

Investigate the relationship between observation availability, service characteristics and model performance.

Supervised learning requires a usable recorded destination outcome. However, the operational prediction population may include services for which no such outcome subsequently becomes available.

The availability of recorded outcomes should therefore be treated as a potentially informative selection mechanism.

Research should investigate:

- Differences between services with and without recorded destination outcomes.
- The relationship between missing observations and operational disruption.
- Differences between historical training and live prediction populations.
- Changes in outcome prevalence over time.
- Changes in predictor distributions.
- Potential changes in the relationship between predictors and outcomes.

Covariate shift, changes in outcome prevalence and changes in conditional predictive relationships should be considered separately.

Where missingness cannot be adequately characterised, sensitivity analysis should be used to investigate the robustness of conclusions to alternative assumptions.

#### Research outputs

- Observation and outcome coverage diagnostics.
- Comparisons of training and operational populations.
- Temporal distribution-shift indicators.
- Sensitivity analyses for incomplete outcome availability.
- Explicit reporting of the populations to which evaluation results apply.

## 5. Model generalisation

### H5 – Corridor-specific and shared predictive models

Investigate the extent to which predictive relationships can be shared between railway corridors.

Candidate approaches include:

- Independent corridor-specific models.
- Destination-specific models combining multiple corridors.
- A shared model with corridor-specific features.
- Shared models with corridor-specific intercepts or interactions.
- Hierarchical or partially pooled statistical models.

A partially pooled approach may allow information to be shared between related corridors while retaining flexibility to represent local operational characteristics.

Evaluation should distinguish between:

- Generalisation to future operating periods.
- Generalisation to changed service patterns.
- Generalisation to previously unseen locations.
- Transferability to corridors not represented during training.

The ability of a model to accept previously unseen categorical values does not, by itself, establish reliable predictive performance.

#### Research outputs

- Comparative evaluation of independent and shared models.
- Corridor-specific calibration diagnostics.
- Temporal and geographical transferability experiments.
- Assessment of the benefits and limitations of partial pooling.

## 6. Spatio-temporal network modelling

### H6 – Railway section observations

Develop a reusable analytical representation of delay accumulation between railway calling points.

For a section extending from an upstream calling point to a downstream calling point, excess running time can be represented as:

`section_excess = downstream_arrival_delay - upstream_departure_delay`

This measures the difference between actual and scheduled running time between the two calling points, provided that the relevant timestamps are valid and consistently reconstructed.

Additional dwell-time delay can be represented separately using the difference between departure and arrival delay at a calling point.

The distinction between running-time and dwell-time delay is important when investigating the spatial distribution of disruption.

Consecutive calling points do not necessarily correspond to individual physical railway network edges. Different services may traverse the same infrastructure while having different stopping patterns.

An initial calling-point section representation should therefore be designed to support subsequent integration with a shared physical network representation.

#### Research outputs

- Validated railway section fact table.
- Section-level observation and timestamp quality metrics.
- Running-time and dwell-time delay representations.
- Documentation of spatial matching assumptions.
- Exploratory spatial and temporal visualisations.

### H7 – Historical network feature construction

Develop reproducible network features describing recent observations from other trains along the remaining route of a target service.

The feature construction process should:

1. Identify the target train and prediction observation.
2. Determine the remaining route to the requested destination.
3. Identify relevant sections traversed by other trains.
4. Restrict observations to those available at prediction time.
5. Exclude observations from the target train itself.
6. Aggregate the contributing observations into network condition features.

Candidate features include:

- Recent mean and median section delay accumulation.
- Upper quantiles of section delay accumulation.
- Proportion of observations exceeding a disruption threshold.
- Number of contributing services.
- Number of contributing section observations.
- Number of distinct remaining-route sections covered.
- Proportion of the remaining route covered.
- Age of contributing observations.
- Spatially and temporally weighted delay estimates.

A general weighted network estimate can be represented as:

`network_delay = sum(w_i * delay_i) / sum(w_i)`

where each weight may depend on observation age, spatial relevance and observation quality.

Alternative weighting functions and lookback windows should be evaluated using development data rather than selected using the final test population.

The feature construction process should support scalable execution over larger historical datasets.

#### Research outputs

- Reusable historical network feature pipeline.
- Automated temporal validity tests.
- Network coverage and freshness diagnostics.
- Computational performance benchmarks.
- Comparison of alternative aggregation and weighting approaches.

### H8 – Predictive value of network observations

Investigate whether recent observations from other trains provide predictive information beyond the current state of the target train.

The analysis should distinguish between:

- Delay already accumulated by the target train.
- Delay subsequently accumulated before reaching the destination.

Future delay accumulation can be represented as:

`future_delay_change = destination_arrival_delay - current_departure_delay`

This quantity provides a useful intermediate target for investigating the information content of network observations.

The research should progress from exploratory association analysis to controlled out-of-sample model comparisons.

Candidate experiments include:

- Correlation and partial correlation analysis.
- Regression of future delay accumulation against network features.
- Feature ablation experiments.
- Comparison of baseline and network-enhanced logistic regression.
- Comparison with nonlinear machine learning models.
- Evaluation under different network observation coverage conditions.

Particular emphasis should be placed on early-journey prediction, where current train delay may provide limited information about future disruption.

Model comparisons should use identical evaluation populations wherever possible.

A network-enhanced model should be considered useful only where it demonstrates reproducible predictive improvement under appropriate independent temporal evaluation.

#### Research outputs

- Baseline and network-enhanced model comparisons.
- Predictive improvement as a function of remaining journey time.
- Feature ablation and sensitivity analyses.
- Relationship between network coverage and predictive improvement.
- Assessment of statistical uncertainty in model performance differences.

## 7. Probability calibration and uncertainty

### H9 – Calibrated predictions and statistical uncertainty

Investigate the reliability of predicted probabilities across corridors, prediction horizons and operating conditions.

Predictive discrimination and probability calibration are distinct properties.

A model may correctly rank services by their relative risk of lateness while producing probabilities that are systematically too high or too low.

Evaluation should include:

- ROC AUC.
- Precision-recall metrics.
- Brier score.
- Brier skill score.
- Logarithmic loss.
- Calibration curves.
- Calibration intercept and slope.
- Observed and predicted outcome prevalence.

The Brier score is defined as:

`BS = mean((p_i - y_i)^2)`

where `p_i` is the predicted probability and `y_i` is the observed binary outcome.

The Brier skill score is defined relative to a reference forecast:

`BSS = 1 - BS_model / BS_reference`

Reference forecasts intended to represent deployable baselines should be estimated from information available before the evaluation period.

Alternative calibration methods may include:

- Intercept recalibration.
- Logistic probability recalibration.
- Isotonic regression.
- Corridor-specific calibration.
- Prediction-horizon-dependent calibration.

Calibration models must be fitted using data separate from the final evaluation population.

Repeated observations from the same train introduce statistical dependence. Services operating on the same day may also be correlated through shared network conditions.

Uncertainty estimation should therefore consider:

- Service-level bootstrap resampling.
- Operating-day bootstrap resampling.
- Hierarchical resampling of days and services.
- Paired resampling for model comparisons.

The appropriate method will depend on the available number of independent operating periods and the structure of the evaluation population.

#### Research outputs

- Calibration diagnostics by corridor and prediction horizon.
- Confidence intervals for predictive performance.
- Uncertainty estimates for incremental model improvements.
- Evaluation of alternative recalibration approaches.
- Explicit reporting of sample size and observation coverage.

## 8. Operational machine learning

### H10 – Live network feature generation

Extend the real-time processing system to construct network condition features using recently received observations from other trains.

The live feature implementation should share definitions with the historical feature pipeline.

The system should explicitly manage:

- Observation availability timestamps.
- Out-of-order and delayed messages.
- Duplicate observations.
- Corrections to previously received information.
- Network observation expiry.
- Feature freshness and coverage.
- Computational latency.

Historical replay and live feature generation should be compared using controlled test datasets.

Where relevant network observations are unavailable, the system should support a baseline prediction or an explicit representation of missing network information.

#### Research outputs

- Real-time network observation state.
- Point-in-time network feature generation.
- Historical and live feature consistency tests.
- Feature availability and latency monitoring.
- Baseline fallback behaviour.

### H11 – Model monitoring and operational reliability

Develop systematic monitoring of the live prediction system.

Monitoring should distinguish between data availability, model behaviour and observed predictive performance.

Candidate monitoring indicators include:

- Number of active and completed journeys.
- Prediction generation latency.
- Prediction and outcome coverage.
- Feature completeness and freshness.
- Predictor distribution changes.
- Predicted probability distribution changes.
- Observed outcome prevalence.
- Calibration drift.
- Predictive performance by corridor and prediction horizon.

Predictions should be associated with explicit model and feature definition versions.

Changes in predictive performance should be interpreted in the context of changes in the evaluated population, observation coverage and operational conditions.

Monitoring should provide evidence to support decisions about model investigation, recalibration and retraining rather than automatically assuming that every distribution change requires a new model.

#### Research outputs

- Versioned prediction and outcome records.
- Operational model performance datasets.
- Monitoring dashboards.
- Documented model review and retraining criteria.
- Reproducible comparison of successive model versions.

## 9. Advanced probabilistic modelling

### H12 – Predictive distributions of future delay

Extend the prediction problem beyond binary destination lateness classification.

Instead of directly estimating the probability of exceeding a single lateness threshold, investigate models that estimate the conditional distribution of future delay accumulation.

Let:

- `D_current` denote the current departure delay.
- `Delta_D` denote future delay accumulation.
- `D_destination` denote destination arrival delay.

Then:

`D_destination = D_current + Delta_D`

The probability of arriving at least `T` minutes late can be expressed as:

`P(D_destination >= T | X) = P(Delta_D >= T - D_current | X)`

where `X` represents the available train and network observations.

This formulation provides a common framework for estimating:

- Expected destination arrival delay.
- Median destination arrival delay.
- Prediction intervals.
- Probability of exceeding different lateness thresholds.
- Uncertainty in future delay accumulation.

Candidate modelling approaches include:

- Conditional quantile regression.
- Distributional regression.
- Heteroscedastic probabilistic regression.
- Mixture distribution models.
- Probabilistic gradient boosting.

The choice of predictive distribution should be informed by the empirical properties of future delay accumulation rather than assuming a particular distribution in advance.

Evaluation should include appropriate probabilistic scoring rules, quantile coverage and prediction interval calibration.

#### Research outputs

- Conditional predictive distributions of destination delay.
- Comparison with direct binary classification.
- Calibrated probabilities across multiple lateness thresholds.
- Prediction interval coverage and sharpness diagnostics.
- Investigation of uncertainty as a function of prediction horizon.

### H13 – Latent spatio-temporal network state

Investigate whether railway disruption can be represented as an evolving latent state over the railway network.

Individual train movements provide incomplete and irregular observations of the underlying operational conditions.

A latent network state model would seek to infer these conditions by combining observations from multiple services across space and time.

A conceptual state-space representation is:

`z_t = F(z_previous) + process_noise`

`y_t = H_t(z_t) + observation_noise`

where:

- `z_t` represents the underlying network state.
- `F` represents its temporal evolution.
- `y_t` represents available railway movement observations.
- `H_t` maps the underlying state to the observations available at time `t`.

The observation operator may vary as different services traverse different sections of the network.

Potential research approaches include:

- Graph-based spatial smoothing.
- State-space models.
- Kalman filtering and related sequential inference methods.
- Gaussian process models with network-aware covariance structures.
- Graph-based probabilistic models.
- Spatially and temporally regularised inverse modelling.

Important research questions include:

- How observable is the underlying network state from available train movements?
- How should observations spanning different calling-point sections be combined?
- How rapidly do inferred disruption conditions evolve?
- How should uncertainty increase in poorly observed parts of the network?
- Can disruption propagation be distinguished from shared external causes?
- Does an inferred network state improve early-journey predictive performance?

Model complexity should increase progressively, with simpler approaches providing reference points for more sophisticated methods.

This work package represents a longer-term exploratory research direction rather than a commitment to a particular modelling architecture.

#### Research outputs

- Mathematical representation of the network state.
- Observation operators linking train movements to network conditions.
- Estimates of spatially and temporally evolving disruption.
- Network state uncertainty visualisations.
- Evaluation of predictive value relative to directly observed network features.

## 10. Research visualisation

Visualisation should support scientific interpretation as well as application usability.

Priority research visualisations include:

| Visualisation | Scientific purpose |
|---|---|
| Predictive performance against remaining journey time | Assess how much advance warning different models provide |
| Baseline and network-enhanced performance curves | Quantify the incremental value of network observations |
| Calibration curves by corridor and horizon | Assess probability reliability |
| Space-time diagrams of railway section delay | Investigate the evolution and propagation of disruption |
| Network observation coverage maps | Identify limitations in spatial information availability |
| Predictive improvement against network coverage | Assess the relationship between information availability and model value |
| Temporal population and performance diagnostics | Investigate distribution shift and model degradation |
| Predictive delay distributions | Communicate uncertainty in future journey outcomes |

Publication of visualisations derived from actual railway observations remains subject to the applicable data access and redistribution requirements.

Synthetic examples can be used to demonstrate analytical methods independently of access to the original railway datasets.

## 11. Research implementation priorities

The work packages are intended to form a progressive research programme.

| Phase | Work packages | Primary objective |
|---|---|---|
| 1 – Evaluation foundations | H1–H4 | Establish trustworthy datasets, temporal validity and evaluation methodology |
| 2 – Model generalisation | H5 | Investigate transferable and corridor-specific predictive relationships |
| 3 – Network feature engineering | H6–H7 | Construct validated spatio-temporal predictors |
| 4 – Predictive improvement | H8–H9 | Establish the predictive value and calibration of network-enhanced models |
| 5 – Operational integration | H10–H11 | Implement and monitor network-enhanced live predictions |
| 6 – Advanced statistical modelling | H12–H13 | Investigate predictive distributions and latent network state inference |

These phases are not rigidly sequential. Exploratory work may inform earlier dataset definitions or motivate changes to the evaluation methodology.

However, advanced model development should build on validated observations, appropriate temporal evaluation and well-understood baseline performance.

## 12. Research principles

The following principles guide the research programme:

- Prefer interpretable and well-understood baselines before increasing model complexity.
- Distinguish predictive association from causal explanation.
- Treat missing observations as a source of uncertainty rather than automatically assigning operational outcomes.
- Preserve the temporal validity of predictors and evaluation populations.
- Quantify uncertainty arising from incomplete and statistically dependent observations.
- Compare models using consistent populations and prediction horizons.
- Distinguish exploratory findings from independently validated predictive improvements.
- Consider the operational availability and computational cost of predictors.
- Maintain reproducible datasets, model definitions and evaluation procedures.
- Respect the applicable data access, licensing and publication requirements.

The overarching objective is not simply to maximise a predictive performance metric, but to understand the information available within the railway system and how that information can support reliable, timely and scientifically interpretable predictions.