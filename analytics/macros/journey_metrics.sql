{% macro journey_performance_metrics() %}

    count(*) as journey_count,

    count(departure_delay_min)
        as valid_departure_count,

    count(arrival_delay_min)
        as valid_arrival_count,

    count(actual_duration_min)
        as valid_duration_count,

    count(*) filter (
        where has_observed_departure
    ) as observed_departure_count,

    count(*) filter (
        where has_observed_arrival
    ) as observed_arrival_count,

    count(*) filter (
        where journey_observation_status = 'both_observed'
    ) as complete_observation_count,

    count(*) filter (
        where journey_observation_status = 'neither_observed'
    ) as neither_observed_count,

    count(*) filter (
        where arrival_observation_status = 'missing_observation'
    ) as missing_arrival_count,

    count(*) filter (
        where departure_observation_status = 'missing_observation'
    ) as missing_departure_count,

    count(*) filter (
        where arrival_observation_status = 'suspect_timestamp'
    ) as suspect_arrival_count,

    count(*) filter (
        where departure_observation_status = 'suspect_timestamp'
    ) as suspect_departure_count,

    100.0 * count(arrival_delay_min)
        / nullif(count(*), 0)
        as valid_arrival_coverage_pct,

    100.0 * count(departure_delay_min)
        / nullif(count(*), 0)
        as valid_departure_coverage_pct,

    100.0 * count(actual_duration_min)
        / nullif(count(*), 0)
        as valid_duration_coverage_pct,

    avg(scheduled_duration_min)
        as mean_scheduled_duration_min,

    avg(scheduled_duration_min) filter (
        where is_valid_actual_duration
    ) as mean_paired_scheduled_duration_min,

    avg(actual_duration_min)
        as mean_actual_duration_min,

    avg(excess_duration_min)
        as mean_excess_duration_min,

    avg(departure_delay_min)
        as mean_departure_delay_min,

    avg(arrival_delay_min)
        as mean_arrival_delay_min,

    avg(delay_change_min)
        as mean_delay_change_min,

    median(arrival_delay_min)
        as median_arrival_delay_min,

    quantile_cont(arrival_delay_min, 0.90)
        as p90_arrival_delay_min,

    quantile_cont(arrival_delay_min, 0.95)
        as p95_arrival_delay_min,

    quantile_cont(arrival_delay_min, 0.99)
        as p99_arrival_delay_min,

    {% for threshold in [5, 10, 15, 30] %}

    count(*) filter (
        where arrival_delay_min >= {{ threshold }}
    ) as late_{{ threshold }}min_count,

    100.0 * count(*) filter (
        where arrival_delay_min >= {{ threshold }}
    ) / nullif(count(arrival_delay_min), 0)
        as late_{{ threshold }}min_pct,

    {% endfor %}

    100.0 * count(*) filter (
        where arrival_delay_min < 5
    ) / nullif(count(*), 0)
        as observed_under_5min_pct

{% endmacro %}