# RailPulse: Historical Analytical Methodology

## 1. Introduction

The historical analytics component of RailPulse explores railway service performance using observations collected through the Historical Service Performance (HSP) API.

The analytical objectives are to:

- Quantify railway punctuality and journey duration.
- Identify temporal patterns in railway performance.
- Understand how delays accumulate or recover during journeys.
- Assess the completeness and quality of historical observations.
- Communicate the limitations of conclusions drawn from incomplete or selectively sampled data.

A central principle is that the quality of an analytical result depends not only on the correctness of its calculation, but also on the characteristics of the underlying observations and the process through which they were obtained.

The analytical transformations are implemented using dbt and DuckDB, with results exposed through an interactive historical dashboard.

For details of the underlying system architecture, see [System architecture](architecture.md).

## 2. Historical dataset

### 2.1 Dataset structure

The historical analytical warehouse distinguishes between:

- Source station observations.
- Distinct station calls.
- Distinct railway services.
- Corridor journeys.
- Source Parquet files.

A service retrieved through multiple corridor collections
may contribute duplicate source observations.

A railway service can also contribute to multiple corridor
journeys. For example, a service travelling from Edinburgh
towards London may contribute to both the Edinburgh–York
and York–Peterborough corridors.

The analytical warehouse explicitly models these relationships
rather than treating all retrieved records as independent
services.

Actual railway datasets and associated empirical research
outputs are maintained separately from the public source
repository.

### 2.2 Corridor sampling

The initial analytical configuration supports four directional
railway corridors.

| Corridor | Origin | Destination | Initial sampling design |
|---|---|---|---|
| Cambridge to London King's Cross | CBG | KGX | Weekdays |
| Edinburgh to York | EDB | YRK | Saturdays |
| Peterborough to York | PBO | YRK | Saturdays |
| York to Peterborough | YRK | PBO | Saturdays |

These sampling designs reflect the original development
objectives of the project.

The Cambridge corridor was selected primarily for weekday
model development, while the East Coast Main Line corridors
were initially selected for Saturday journey prediction
experiments.

Historical samples are therefore not intended to provide
a comprehensive record of railway operations.

Differences between corridors may reflect differences in
operating conditions, service characteristics, sampling
periods and days of the week, rather than differences in
underlying railway reliability alone.

### 2.3 Illustrative examples

The numerical case studies in this document use independently
constructed hypothetical examples to explain the analytical
methodology.

They do not represent actual railway observations, empirical
RailPulse research findings or measured results from the
automated synthetic integration tests.

## 3. Analytical units and data grains

Three principal analytical units are distinguished.

| Unit | Definition |
|---|---|
| Service | An individual railway service identified by its RID |
| Station call | An ordered location observation within a service |
| Corridor journey | The segment of a service between a specified origin and destination |

Historical API responses may contain the complete route of a service, including locations outside the corridor for which the service was retrieved.

Corridor journey statistics are therefore calculated using the relevant origin departure and destination arrival observations, rather than the first and last observations of the complete service.

Automated analytical tests verify that each corridor membership has identifiable endpoints in the correct sequence.

This prevents observations outside the monitored corridor from incorrectly contributing to journey duration or endpoint punctuality statistics.

## 4. Observation quality and validation

### 4.1 Observation availability

A scheduled railway event does not necessarily have a corresponding actual observation.

Missing observations may arise from:

- Service cancellations.
- Diversions or altered stopping patterns.
- Incomplete reporting.
- Disruption to railway operations or data collection.
- Other limitations of the source data.

The absence of an actual observation does not, by itself, establish which of these explanations applies.

RailPulse therefore distinguishes missing observations from confirmed delay measurements and does not automatically classify missing arrivals as cancellations.

Available reason codes are retained for subsequent investigation.

### 4.2 Timestamp validation

Delay is calculated as the difference between actual and scheduled event timestamps.

$$
D = \frac{t_{\mathrm{actual}}-t_{\mathrm{scheduled}}}{60}
$$

where timestamps are expressed in seconds and delay is expressed in minutes.

Positive values represent late observations, while negative values represent early observations.

Historical railway data can contain timestamp anomalies, including incorrectly reconstructed calendar dates and implausibly large calculated delays.

RailPulse applies provisional plausibility bounds of −60 to 360 minutes to historical arrival and departure delays.

These bounds are configurable within the dbt project.

They are intended as data quality safeguards rather than definitions of physically possible railway delays. Genuine extreme disruptions may fall outside these bounds.

Original observations are retained, allowing alternative validation policies to be investigated without recollecting the source data.

### 4.3 Observation status

Each station arrival and departure is assigned an observation status.

| Status | Interpretation |
|---|---|
| `not_scheduled` | No corresponding scheduled event |
| `missing_observation` | Scheduled event without an actual observation |
| `suspect_timestamp` | Actual observation with an implausible calculated delay |
| `observed` | Observation satisfying the current validation criteria |

Only validated delay measurements contribute to the corresponding delay statistics.

This approach avoids silently replacing missing or suspect measurements with zero.

### 4.4 Automated validation

The analytical warehouse includes tests covering:

- Uniqueness of service and station-call identifiers.
- Consistency of service attributes.
- Referential integrity between analytical models.
- Preservation of service-corridor memberships.
- Correct ordering of corridor endpoints.
- Positive journey durations.
- Consistency between journey duration and delay calculations.
- Reconciliation of aggregated journey counts.
- Valid ranges and denominators for performance metrics.

These tests establish internal consistency within the analytical dataset. They do not guarantee that every source observation accurately represents the underlying railway event.

## 5. Punctuality metrics

### 5.1 Observation coverage

Let:

- $N$ denote the number of sampled corridor journeys.
- $N_v$ denote the number with valid destination arrival observations.
- $N_L(k)$ denote the number of valid arrivals at least $k$ minutes late.

Arrival observation coverage is defined as:

$$
C = \frac{N_v}{N}
$$

This measures the completeness of valid arrival observations within the sampled dataset.

It does not measure the proportion of all operating railway services captured by the historical collection process.

### 5.2 Conditional punctuality

The proportion of observed arrivals at least $k$ minutes late is:

$$
p_{\mathrm{late,observed}}(k)
=
\frac{N_L(k)}{N_v}
$$

RailPulse calculates lateness statistics using thresholds of 5, 10, 15 and 30 minutes.

These are analytical thresholds used within the application and should not automatically be interpreted as equivalent to official railway performance indicators.

The conditional lateness proportion describes journeys for which valid arrival information is available.

It does not necessarily describe all sampled journeys.

### 5.3 All-journey outcome proportions

A complementary representation divides the sampled journeys into three mutually exclusive groups:

$$
p_{\mathrm{under}}(k)
=
\frac{N_v-N_L(k)}{N}
$$

$$
p_{\mathrm{late}}(k)
=
\frac{N_L(k)}{N}
$$

$$
p_{\mathrm{unknown}}
=
\frac{N-N_v}{N}
$$

By construction:

$$
p_{\mathrm{under}}(k)
+
p_{\mathrm{late}}(k)
+
p_{\mathrm{unknown}}
=1
$$

This representation preserves the unknown outcome category rather than implicitly excluding it from the visualisation.

### 5.4 Delay distributions

Railway delay distributions are commonly asymmetric, with a relatively large number of small delays and a smaller number of substantial delays.

RailPulse therefore reports several complementary distributional statistics.

| Statistic | Interpretation |
|---|---|
| Mean | Average observed delay, sensitive to large disruptions |
| Median | Typical observed delay |
| 90th percentile | Delay exceeded by approximately 10% of valid observations |
| 95th percentile | Delay exceeded by approximately 5% of valid observations |
| 99th percentile | Characterisation of the extreme upper tail |

Reporting these statistics together provides a more informative description than reporting mean delay alone.

All statistics remain conditional on the availability of valid observations.

## 6. Illustrative case study: the importance of statistical denominators

Consider a hypothetical dataset containing 100 sampled
journeys, of which 80 have valid destination arrival
observations.

Using a ten-minute lateness threshold:

| Arrival outcome | Journeys | Percentage of all sampled journeys |
|---|---:|---:|
| Observed arrival less than 10 minutes late | 60 | 60% |
| Observed arrival at least 10 minutes late | 20 | 20% |
| No valid arrival observation | 20 | 20% |
| **Total** | **100** | **100%** |

Arrival observation coverage is:

$$
\frac{80}{100}=80\%
$$

The conditional late arrival percentage is:

$$
\frac{20}{80}=25\%
$$

The proportion of all sampled journeys known to have
arrived at least ten minutes late is:

$$
\frac{20}{100}=20\%
$$

Both lateness statistics are correct, but they answer
different questions.

The first describes observed punctuality, while the second
describes the proportion of the entire sample with a known
late outcome.

### 6.1 Uncertainty arising from missing outcomes

Suppose, for illustration, that every sampled journey has
a meaningful binary late or not-late arrival outcome.

Without making further assumptions about the missing
observations, the overall late arrival proportion is
bounded by:

$$
\frac{N_L}{N}
\leq
p_{\mathrm{late,true}}
\leq
\frac{N_L+N-N_v}{N}
$$

For the hypothetical dataset:

$$
20\%
\leq
p_{\mathrm{late,true}}
\leq
40\%
$$

The lower bound assumes that none of the unknown outcomes
were late. The upper bound assumes that all were late.

These are worst-case identification bounds, not statistical
confidence intervals.

They illustrate uncertainty arising from incomplete
information rather than sampling variability.

The binary outcome assumption is itself a simplification.
Cancelled or diverted services may not have a meaningful
arrival delay at the intended destination and would require
a more comprehensive outcome classification.

### 6.2 Dashboard representation

The historical dashboard presents conditional punctuality
statistics alongside arrival observation coverage and an
all-journey outcome distribution.

Displaying these quantities together reduces the risk of
interpreting incomplete observations as evidence of good
railway performance.

The all-journey outcome representation explicitly retains
the unknown outcome category.

## 7. Journey duration and delay propagation

### 7.1 Journey duration

For a defined corridor, scheduled journey duration is:

$$
T_s
=
t_{\mathrm{scheduled,arrival}}
-
t_{\mathrm{scheduled,departure}}
$$

Actual journey duration is:

$$
T_a
=
t_{\mathrm{actual,arrival}}
-
t_{\mathrm{actual,departure}}
$$

Actual journey duration is calculated only where both endpoint observations satisfy the validation criteria and the resulting duration is positive.

### 7.2 Excess journey duration

The additional time taken during the journey relative to its schedule is:

$$
E=T_a-T_s
$$

Let departure and arrival delays be:

$$
D_d
=
t_{\mathrm{actual,departure}}
-
t_{\mathrm{scheduled,departure}}
$$

$$
D_a
=
t_{\mathrm{actual,arrival}}
-
t_{\mathrm{scheduled,arrival}}
$$

Substitution gives:

$$
\begin{aligned}
E
&=
(t_{\mathrm{actual,arrival}}
-
t_{\mathrm{actual,departure}})\\
&\quad -
(t_{\mathrm{scheduled,arrival}}
-
t_{\mathrm{scheduled,departure}})\\
&=D_a-D_d
\end{aligned}
$$

Excess journey duration is therefore equivalent to the change in delay between the monitored origin and destination.

Positive values indicate that delay accumulated during the journey. Negative values indicate that some delay was recovered.

The warehouse explicitly tests this mathematical identity for valid paired observations.

### 7.3 Matched comparisons

A comparison of average scheduled and actual journey durations can be misleading if the two averages describe different sets of services.

For example, scheduled journey durations may be available for every sampled journey, while actual journey durations are available only for a subset.

RailPulse therefore calculates paired duration comparisons over the same set of valid journeys.

For the set $V$ of journeys with valid paired durations:

$$
\overline{E}
=
\frac{1}{|V|}
\sum_{i\in V}
(T_{a,i}-T_{s,i})
$$

Consequently:

$$
\overline{E}
=
\overline{T}_{a,V}
-
\overline{T}_{s,V}
$$

The dashboard reports matched scheduled duration, actual duration and additional journey time together with the corresponding observation coverage.

### 7.4 Illustrative matched duration comparison

Consider two hypothetical railway corridors.

| Corridor | Mean matched scheduled duration | Mean actual duration | Mean additional duration | Valid duration coverage |
|---|---:|---:|---:|---:|
| A | 60 min | 63 min | 3 min | 80% |
| B | 120 min | 126 min | 6 min | 95% |

The scheduled and actual duration statistics describe
the same set of valid paired observations within each
corridor.

Although the mean additional duration is greater for
corridor B, its scheduled journeys are also longer.

Absolute delay accumulation alone is therefore not
necessarily sufficient to establish which corridor
performs better.

Possible complementary measures include additional
duration relative to scheduled duration and comparisons
between services with similar journey characteristics.

In this example, the ratio of mean additional duration
to mean matched scheduled duration is 5% for both
corridors.

This ratio is not necessarily equivalent to the mean
of individual journey-level duration ratios.

Differences between corridors should also be interpreted
in the context of service characteristics, sampling
patterns and observation completeness.

## 8. Temporal analysis

### 8.1 Hourly performance

Journeys are grouped by their scheduled origin departure hour.

Using scheduled rather than actual departure time avoids moving delayed services into later hourly groups solely because they departed late.

Hourly visualisations distinguish:

- Observed arrivals below the lateness threshold.
- Observed arrivals meeting or exceeding the lateness threshold.
- Journeys without valid arrival observations.

The stacked outcome proportions use all sampled journeys within the hourly group as their denominator.

Conditional punctuality statistics can then be interpreted alongside the corresponding observation coverage.

### 8.2 Daily performance

Daily performance metrics are grouped by service date.

Mean and median arrival delays are displayed alongside daily observation coverage.

This enables periods of apparently unusual railway performance to be investigated in the context of changes in data completeness.

The synchronised daily charts support investigation of
whether changes in observed delay statistics coincide
with changes in observation completeness.

Such associations may motivate further investigation,
but do not establish the underlying cause of either
the performance changes or the missing observations.

### 8.3 Unsampled dates

A date with no sampled journeys is not equivalent to a date on which no railway services operated.

The analytical coverage model therefore includes a calendar of dates across the warehouse coverage period.

Unsampled dates are retained explicitly, with zero sampled journeys and undefined observation coverage.

Delay trend charts do not interpolate across these dates.

This is particularly important for corridors collected only on selected days of the week.

## 9. Illustrative case study: observation completeness and selection bias

### 9.1 Hypothetical operating day A

Consider a hypothetical operating day with incomplete
destination arrival observations.

| Metric | Value |
|---|---:|
| Sampled journeys | 100 |
| Valid arrival observations | 40 |
| Journeys with complete endpoint observations | 40 |
| Arrival observation coverage | 40% |
| Mean observed arrival delay | 1 min |
| Observed arrivals at least 10 minutes late | 2 |
| Conditional late arrival percentage | 5% |

Considered in isolation, the delay statistics might
suggest a day of good railway performance.

However, 60 of the 100 sampled journeys have no valid
destination arrival observation.

The observed delay distribution therefore describes
less than half of the sampled journeys.

### 9.2 Potential selection bias

Suppose that a comparison of scheduled journey durations
reveals the following differences.

| Journey group | Mean scheduled duration |
|---|---:|
| All sampled journeys | 64 min |
| Journeys with complete endpoint observations | 85 min |
| Journeys without complete endpoint observations | 50 min |

The journeys contributing to the paired duration statistics
are longer, on average, than those excluded from them.

This hypothetical example illustrates how the availability
of complete observations may be associated with an
observable service characteristic.

In an actual dataset, such an association would provide
a reason to investigate whether the complete-case sample
can be treated as a representative subset of the sampled
journeys.

Possible explanations might include differences in service
patterns, operational disruption or reporting behaviour.

The association alone would not establish the underlying
cause.

### 9.3 Hypothetical operating day B

Consider a contrasting hypothetical operating day.

| Metric | Value |
|---|---:|
| Sampled journeys | 100 |
| Valid arrival observations | 25 |
| Arrival observation coverage | 25% |
| Mean observed arrival delay | 18 min |
| Observed arrivals at least 10 minutes late | 10 |
| Conditional late arrival percentage | 40% |

In this example, the observed journeys exhibit relatively
high delays, while most sampled journeys lack valid
arrival observations.

Together, the two hypothetical examples illustrate that
poor observation coverage can coincide with either
apparently good or apparently poor punctuality.

Without additional information about the missingness
mechanism, there is no general justification for assuming
that missing observations would increase or decrease
the calculated mean delay.

### 9.4 Implications for statistical inference

Missing data mechanisms are commonly distinguished as:

| Mechanism | Interpretation |
|---|---|
| Missing completely at random (MCAR) | Missingness is independent of observed and unobserved variables |
| Missing at random (MAR) | Conditional on observed information, missingness does not depend on the missing values |
| Missing not at random (MNAR) | Missingness depends on missing values even after conditioning on observed information |

An association between observation completeness and
scheduled journey duration would provide evidence against
the MCAR assumption, subject to statistical uncertainty.

Such an association would not, by itself, establish
whether the missingness mechanism is MAR or MNAR.

Further investigation would be required before applying
statistical corrections such as inverse probability
weighting or multiple imputation.

These approaches require assumptions about the missingness
mechanism and the availability of relevant explanatory
variables.

Sensitivity analysis may also be necessary where the
missingness mechanism cannot be adequately established.

RailPulse therefore prioritises transparent reporting
of observation coverage over introducing potentially
unjustified corrections.

## 10. Illustrative case study: sampling coverage versus observation completeness

Data completeness has at least two distinct dimensions:

1. Which dates and services are represented in the collected sample?
2. How much valid information is available for those sampled services?

Consider two hypothetical railway corridors.

| Metric | Corridor A | Corridor B |
|---|---:|---:|
| Sampled journeys | 1,000 | 200 |
| Sampled days | 20 | 4 |
| Sampling pattern | Weekdays | Saturdays |
| Valid arrival observation coverage | 80% | 95% |

Corridor B has higher arrival observation completeness,
but a more restricted temporal sampling pattern.

### 10.1 Weekday sampling

For a corridor collected on weekdays, the coverage
calendar distinguishes unsampled weekend dates from
sampled weekdays.

Within sampled weekdays, the calendar separately
communicates the completeness of valid arrival
observations.

A gap in the sampling calendar is therefore not
interpreted as evidence of missing movement observations
within an otherwise sampled service population.

### 10.2 Saturday-only sampling

For a corridor collected only on Saturdays, observation
coverage may be high on every sampled date while most
calendar dates remain unsampled.

Excellent observation completeness does not necessarily
imply comprehensive temporal coverage.

Neither hypothetical corridor should automatically
be considered representative of railway performance
across all days of the week.

The coverage calendar makes both dimensions of data
completeness visible within a common representation.

### 10.3 Coverage classification

The calendar uses the following descriptive categories:

| Category | Interpretation |
|---|---|
| No sampled data | No journeys represented for the date |
| Low coverage | Below 70% valid arrival observations |
| Intermediate coverage | At least 70% but below 90% |
| High coverage | At least 90% |
| Coverage unavailable | Sampled data exists but coverage cannot be calculated |

These thresholds are provisional visualisation choices rather than statistically derived quality standards.

The underlying numerical coverage values and journey counts remain available for individual dates.

## 11. Visualisation principles

The historical dashboard is designed to make analytical limitations visible rather than relegating them to supporting documentation.

| Design choice | Analytical rationale |
|---|---|
| Coverage displayed alongside punctuality | Makes observation completeness visible when interpreting delay statistics |
| Explicit unknown outcome category | Prevents missing observations from disappearing from all-journey proportions |
| Mean and median delay trends | Reveals differences between typical and extreme delays |
| Upper delay percentiles | Describes distributional behaviour beyond average performance |
| Matched journey duration comparisons | Ensures scheduled and actual durations describe equivalent samples |
| Unsampled dates retained | Distinguishes collection gaps from railway performance |
| Synchronised daily charts | Supports comparison of delay and observation coverage |
| Interactive coverage calendar | Reveals temporal sampling patterns and incomplete observations |

Date-range selection applies to the historical temporal analysis. The overall corridor and hourly summary metrics currently describe the complete available corridor sample.

The distinction between full-sample summaries and selected-period trends should be retained as the dashboard develops.

## 12. Limitations and future analytical development

The current historical analytics implementation provides a foundation for more comprehensive railway performance analysis.

Important limitations and potential extensions include:

| Area | Current limitation | Potential extension |
|---|---|---|
| Temporal sampling | Selected weekdays or Saturdays | Broader and more systematic collection |
| Geographic coverage | Four initial corridors | Additional routes and network-level analysis |
| Missing observations | Causes not fully classified | Investigation of reason codes and complementary data sources |
| Cancellation analysis | Missing arrivals not classified as cancellations | Validated cancellation and diversion outcomes |
| Timestamp validation | Fixed provisional plausibility bounds | Context-dependent validation and sensitivity analysis |
| Statistical uncertainty | Primarily descriptive statistics | Cluster-aware uncertainty estimation |
| Corridor comparisons | Differences in sampling and service characteristics | Stratification and standardisation |
| Delay propagation | Endpoint delay change | Station-level and segment-level analysis |
| Historical aggregation | Precomputed analytical marts | Dynamic date-range and multidimensional queries |
| Predictive analytics | Initial baseline probability models | Calibration, prospective evaluation and operational monitoring |

Future uncertainty estimation should account for dependence between railway services affected by shared operating conditions or network disruptions.

Where appropriate, service-level or day-level resampling may provide more realistic uncertainty estimates than treating all observations as independent.

More comprehensive historical analysis will also support
the development and evaluation of live delay prediction
models.

The [scientific research roadmap](research_roadmap.md)
describes proposed work on reproducible evaluation
datasets, informative missingness, model generalisation,
spatio-temporal network features and probabilistic
modelling of future delay accumulation.

## 13. Summary

RailPulse combines reproducible analytical transformations with explicit consideration of observation quality, sampling and statistical interpretation.

The analytical methodology and illustrative examples highlight several important principles:

- Correctly calculated statistics can still be misleading when observations are incomplete.
- Statistical denominators must be defined and communicated explicitly.
- Matched samples are necessary for meaningful journey duration comparisons.
- Missingness can be associated with observable service characteristics.
- High observation completeness does not guarantee representative sampling.
- Data quality should be visible within analytical interfaces rather than treated solely as an upstream engineering concern.

These principles provide a foundation for extending RailPulse towards more comprehensive railway performance analysis, reliable predictive modelling and natural language analytical exploration.

Actual railway observations and empirical research outputs
are maintained separately from the public methodological
documentation in accordance with the project's
[data sources, licensing and publication policy](data_sources_and_licensing.md).
