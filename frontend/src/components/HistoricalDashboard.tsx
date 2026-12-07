import { useEffect, useState } from 'react'

import {
  getHistoricalCorridors,
  getHistoricalPerformance,
  getHistoricalHourly,
  type HistoricalCorridor,
  type CorridorPerformance,
  type HourlyPerformance,
} from '../api/historical'

import HourlyOutcomesChart from './charts/HourlyOutcomesChart'
import HistoricalTrends from './HistoricalTrends'

import '../HistoricalDashboard.css'


const DAY_NAMES = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
]


function formatNumber(value: number): string {
  return value.toLocaleString('en-GB')
}


function formatMetric(
  value: number | null,
  suffix = '',
  decimals = 1,
): string {
  if (value === null) return '—'

  return `${value.toFixed(decimals)}${suffix}`
}


function formatDate(value: string | null): string {
  if (!value) return '—'

  return new Date(`${value}T00:00:00Z`)
    .toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      timeZone: 'UTC',
    })
}


function formatSampledDays(
  days: number[] | null,
): string {
  if (!days?.length) return 'No sampled days'

  const key = days.join(',')

  if (key === '1,2,3,4,5') {
    return 'Monday–Friday'
  }

  if (key === '1,2,3,4,5,6,7') {
    return 'All days of the week'
  }

  if (key === '6,7') {
    return 'Weekends'
  }

  return days
    .map(day => DAY_NAMES[day - 1])
    .join(', ')
}


interface MetricCardProps {
  label: string
  value: string
  description: string
}


function MetricCard({
  label,
  value,
  description,
}: MetricCardProps) {
  return (
    <div className="historical-metric-card">
      <span className="historical-metric-label">
        {label}
      </span>

      <strong className="historical-metric-value">
        {value}
      </strong>

      <span className="historical-metric-description">
        {description}
      </span>
    </div>
  )
}


function ArrivalOutcomes({
  performance,
}: {
  performance: CorridorPerformance
}) {
  const total = performance.journey_count

  const satisfactory =
    performance.valid_arrival_count -
    performance.late_10min_count

  const late = performance.late_10min_count

  const unknown =
    total - performance.valid_arrival_count

  const outcomes = [
    {
      label: 'Less than 10 min late',
      count: satisfactory,
      className: 'outcome-satisfactory',
    },
    {
      label: 'At least 10 min late',
      count: late,
      className: 'outcome-late',
    },
    {
      label: 'No valid arrival observation',
      count: unknown,
      className: 'outcome-unknown',
    },
  ]

  function percentage(count: number) {
    return total > 0 ? 100 * count / total : 0
  }

  return (
    <section className="historical-panel">
      <h2>Arrival outcomes</h2>

      <p className="historical-description">
        Outcomes as a proportion of all sampled journeys.
      </p>

      <div
        className="outcome-bar"
        aria-hidden="true"
      >
        {outcomes.map(outcome => (
          <div
            key={outcome.className}
            className={outcome.className}
            style={{
              width: `${percentage(outcome.count)}%`,
            }}
          />
        ))}
      </div>

      <div className="outcome-legend">
        {outcomes.map(outcome => (
          <div
            className="outcome-legend-row"
            key={outcome.className}
          >
            <span
              className={`outcome-dot ${outcome.className}`}
            />

            <span className="outcome-label">
              {outcome.label}
            </span>

            <strong>
              {percentage(outcome.count).toFixed(1)}%
            </strong>

            <span className="outcome-count">
              {formatNumber(outcome.count)}
            </span>
          </div>
        ))}
      </div>

      <p className="historical-note">
        Missing arrival observations may reflect disruption,
        cancellations, diversions or incomplete reporting.
        They are not automatically classified as cancellations.
      </p>
    </section>
  )
}


function HistoricalDashboard() {
  const [corridors, setCorridors] =
    useState<HistoricalCorridor[]>([])

  const [selectedCode, setSelectedCode] =
    useState('')

  const [corridorsLoading, setCorridorsLoading] =
    useState(true)

  const [corridorsError, setCorridorsError] =
    useState<string | null>(null)

const [performanceState, setPerformanceState] =
  useState<{
    corridorCode: string
    data: CorridorPerformance | null
    hourly: HourlyPerformance[]
    error: string | null
  } | null>(null)


  // Load available corridors once when the dashboard mounts.

  useEffect(() => {
    const controller = new AbortController()

    async function loadCorridors() {
      try {
        const data = await getHistoricalCorridors(
          controller.signal
        )

        if (controller.signal.aborted) return

        setCorridors(data)

        const firstAvailable =
          data.find(corridor => corridor.journey_count > 0)
          ?? data[0]

        setSelectedCode(
          firstAvailable?.corridor_code ?? ''
        )

        setCorridorsError(null)

      } catch (err) {
        if (controller.signal.aborted) return

        setCorridorsError(
          err instanceof Error
            ? err.message
            : 'Unable to load historical corridors'
        )

      } finally {
        if (!controller.signal.aborted) {
          setCorridorsLoading(false)
        }
      }
    }

    void loadCorridors()

    return () => controller.abort()

  }, [])


  // Reload performance whenever the selected corridor changes.

  useEffect(() => {
    if (!selectedCode) return

    const controller = new AbortController()

    async function loadPerformance() {
        try {
            const [data, hourly] = await Promise.all([
            getHistoricalPerformance(
                selectedCode,
                controller.signal,
            ),
            getHistoricalHourly(
                selectedCode,
                controller.signal,
            ),
            ])

            if (controller.signal.aborted) return

            setPerformanceState({
            corridorCode: selectedCode,
            data,
            hourly,
            error: null,
            })

        } catch (err) {
            if (controller.signal.aborted) return

            setPerformanceState({
            corridorCode: selectedCode,
            data: null,
            hourly: [],
            error: err instanceof Error
                ? err.message
                : 'Unable to load historical performance',
            })
        }
    }

    void loadPerformance()

    return () => controller.abort()

  }, [selectedCode])


  const selectedCorridor = corridors.find(
    corridor => corridor.corridor_code === selectedCode
  )

  const currentState =
    performanceState?.corridorCode === selectedCode
      ? performanceState
      : null

  const performance = currentState?.data ?? null

  const performanceLoading =
    Boolean(selectedCode) && currentState === null


  if (corridorsLoading) {
    return <p role="status">Loading historical corridors…</p>
  }

  if (corridorsError) {
    return <p className="error" role="alert">{corridorsError}</p>
  }

  if (corridors.length === 0) {
    return <p>No historical corridors available.</p>
  }


  return (
    <main className="historical-dashboard">

      <section className="historical-panel">

        <label
          className="historical-filter-label"
          htmlFor="historical-corridor"
        >
          Historical corridor
        </label>

        <select
          id="historical-corridor"
          className="corridor-select historical-corridor-select"
          value={selectedCode}
          onChange={event => {
            setPerformanceState(null)
            setSelectedCode(event.target.value)
          }}
        >
          {corridors.map(corridor => (
            <option
              key={corridor.corridor_code}
              value={corridor.corridor_code}
            >
              {corridor.corridor_name}
            </option>
          ))}
        </select>

        {selectedCorridor && (
          <div className="historical-sampling">

            <strong>
              {selectedCorridor.first_service_date
                ? `${formatDate(selectedCorridor.first_service_date)} – ${formatDate(selectedCorridor.last_service_date)}`
                : 'No historical data'}
            </strong>

            <span>
              {selectedCorridor.sampled_day_count} sampled days
              {' · '}
              {formatSampledDays(
                selectedCorridor.sampled_days_of_week
              )}
            </span>

            <span className="historical-note">
              Statistics represent the available historical
              sample, not necessarily all services operating
              during this period.
            </span>

          </div>
        )}

      </section>

      {performanceLoading && (
        <p role="status">Loading historical performance…</p>
      )}

      {currentState?.error && (
        <p className="error" role="alert">
          {currentState.error}
        </p>
      )}

      {currentState &&
        !currentState.error &&
        !performance && (
          <p>No historical performance data for this corridor.</p>
      )}

      {performance && (
        <>

          <div className="historical-metrics">

            <MetricCard
              label="Sampled journeys"
              value={formatNumber(
                performance.journey_count
              )}
              description={
                `${performance.sampled_day_count} sampled days`
              }
            />

            <MetricCard
              label="Mean arrival delay"
              value={formatMetric(
                performance.mean_arrival_delay_min,
                ' min'
              )}
              description="Among valid arrival observations"
            />

            <MetricCard
              label="At least 10 min late"
              value={formatMetric(
                performance.late_10min_pct,
                '%'
              )}
              description={
                `${formatNumber(performance.late_10min_count)} of ${formatNumber(performance.valid_arrival_count)} valid arrivals`
              }
            />

            <MetricCard
              label="Arrival data coverage"
              value={formatMetric(
                performance.valid_arrival_coverage_pct,
                '%'
              )}
              description={
                `${formatNumber(performance.valid_arrival_count)} valid arrival observations`
              }
            />

          </div>

          <ArrivalOutcomes performance={performance} />
            <HourlyOutcomesChart
              records={currentState?.hourly ?? []}
            />
            {selectedCorridor && (
            <HistoricalTrends
                key={selectedCorridor.corridor_code}
                corridor={selectedCorridor}
            />
            )}
          <section className="historical-panel">

            <h2>Arrival delay distribution</h2>

            <p className="historical-description">
              Delay statistics for journeys with valid
              arrival observations.
            </p>

            <div className="historical-stat-grid">

              <MetricCard
                label="Median"
                value={formatMetric(
                  performance.median_arrival_delay_min,
                  ' min'
                )}
                description="50th percentile"
              />

              <MetricCard
                label="90th percentile"
                value={formatMetric(
                  performance.p90_arrival_delay_min,
                  ' min'
                )}
                description="90% of valid arrivals at or below"
              />

              <MetricCard
                label="95th percentile"
                value={formatMetric(
                  performance.p95_arrival_delay_min,
                  ' min'
                )}
                description="95% of valid arrivals at or below"
              />

            </div>

          </section>

          <section className="historical-panel">

            <h2>Journey duration</h2>

            <p className="historical-description">
              Scheduled and actual durations compared using
              the same journeys.
            </p>

            <div className="historical-stat-grid">

              <MetricCard
                label="Mean scheduled"
                value={formatMetric(
                  performance.mean_paired_scheduled_duration_min,
                  ' min'
                )}
                description="Matched sample"
              />

              <MetricCard
                label="Mean actual"
                value={formatMetric(
                  performance.mean_actual_duration_min,
                  ' min'
                )}
                description="Matched sample"
              />

              <MetricCard
                label="Mean additional time"
                value={formatMetric(
                  performance.mean_excess_duration_min,
                  ' min'
                )}
                description="Actual minus scheduled"
              />

            </div>

            <p className="historical-note">
              Based on{' '}
              {formatNumber(performance.valid_duration_count)}
              {' '}journeys with valid durations
              {' ('}
              {formatMetric(
                performance.valid_duration_coverage_pct,
                '%'
              )}
              {' of the historical sample).'}
            </p>

          </section>

          <p className="disclaimer">
            Experimental historical railway analysis.
            Statistics are derived from the available HSP
            data and are not official railway performance figures.
          </p>

        </>
      )}

    </main>
  )
}


export default HistoricalDashboard