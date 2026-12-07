import { useEffect, useState } from 'react'

import {
  getHistoricalDaily,
  getHistoricalCoverage,
  type HistoricalCorridor,
  type DailyPerformance,
  type CoverageRecord,
} from '../api/historical'

import DailyDelayChart from './charts/DailyDelayChart'
import DailyCoverageChart from './charts/DailyCoverageChart'
import CoverageCalendar from './charts/CoverageCalendar'


export interface DailyTrendRecord {
  date: string
  hasHistoricalData: boolean
  journeyCount: number
  validArrivalCount: number
  meanDelay: number | null
  medianDelay: number | null
  coverage: number | null
}


function prepareTrendData(
  daily: DailyPerformance[],
  coverage: CoverageRecord[],
): DailyTrendRecord[] {

  const dailyByDate = new Map(
    daily.map(record => [record.service_date, record])
  )

  return [...coverage]
    .sort((a, b) =>
      a.service_date.localeCompare(b.service_date)
    )
    .map(record => {

      const performance = dailyByDate.get(
        record.service_date
      )

      return {
        date: record.service_date,
        hasHistoricalData: record.has_historical_data,
        journeyCount: record.journey_count,
        validArrivalCount: record.valid_arrival_count,

        meanDelay:
          performance?.mean_arrival_delay_min ?? null,

        medianDelay:
          performance?.median_arrival_delay_min ?? null,

        coverage:
          record.valid_arrival_coverage_pct,
      }
    })
}


interface TrendsState {
  startDate: string
  endDate: string
  records: DailyTrendRecord[]
  error: string | null
}


function HistoricalTrends({
  corridor,
}: {
  corridor: HistoricalCorridor
}) {

  const firstDate = corridor.first_service_date ?? ''
  const lastDate = corridor.last_service_date ?? ''

  const [startDate, setStartDate] = useState(firstDate)
  const [endDate, setEndDate] = useState(lastDate)

  const [state, setState] =
    useState<TrendsState | null>(null)

  const validRange = Boolean(
    startDate &&
    endDate &&
    startDate <= endDate &&
    startDate >= firstDate &&
    endDate <= lastDate
  )

  useEffect(() => {

    if (!validRange) return

    const controller = new AbortController()

    async function loadTrends() {

      try {

        const dateRange = {
          startDate,
          endDate,
        }

        const [daily, coverage] = await Promise.all([
          getHistoricalDaily(
            corridor.corridor_code,
            dateRange,
            controller.signal,
          ),
          getHistoricalCoverage(
            corridor.corridor_code,
            dateRange,
            controller.signal,
          ),
        ])

        if (controller.signal.aborted) return

        setState({
          startDate,
          endDate,
          records: prepareTrendData(daily, coverage),
          error: null,
        })

      } catch (err) {

        if (controller.signal.aborted) return

        setState({
          startDate,
          endDate,
          records: [],
          error: err instanceof Error
            ? err.message
            : 'Unable to load historical trends',
        })
      }
    }

    void loadTrends()

    return () => controller.abort()

  }, [
    corridor.corridor_code,
    startDate,
    endDate,
    validRange,
  ])


  const currentState =
    state?.startDate === startDate &&
    state?.endDate === endDate
      ? state
      : null

  const loading = validRange && !currentState

  const records = currentState?.records ?? []

  const sampledDays = records.filter(
    record => record.hasHistoricalData
  ).length

  const totalJourneys = records.reduce(
    (sum, record) => sum + record.journeyCount,
    0,
  )

  const validArrivals = records.reduce(
    (sum, record) => sum + record.validArrivalCount,
    0,
  )

  const overallCoverage = totalJourneys > 0
    ? 100 * validArrivals / totalJourneys
    : null


  if (!firstDate || !lastDate) return null


  return (
    <section className="historical-panel">

      <h2>Historical trends</h2>

      <p className="historical-description">
        Explore daily arrival delays alongside observation
        coverage over the selected date range.
      </p>

      <div className="historical-date-controls">

        <label>
          From
          <input
            type="date"
            value={startDate}
            min={firstDate}
            max={endDate || lastDate}
            onChange={event =>
              setStartDate(event.target.value)
            }
          />
        </label>

        <label>
          To
          <input
            type="date"
            value={endDate}
            min={startDate || firstDate}
            max={lastDate}
            onChange={event =>
              setEndDate(event.target.value)
            }
          />
        </label>

        <button
          type="button"
          onClick={() => {
            setStartDate(firstDate)
            setEndDate(lastDate)
          }}
        >
          Full date range
        </button>

      </div>

      {!validRange && (
        <p>Please select a valid date range.</p>
      )}

      {loading && (
        <p>Loading historical trends…</p>
      )}

      {validRange && currentState?.error && (
        <p role="alert">{currentState.error}</p>
      )}

      {validRange &&
        currentState &&
        !currentState.error && (

        <>

          <div className="historical-trend-summary">

            <span>
              <strong>{sampledDays}</strong>
              {' '}sampled days
            </span>

            <span>
              <strong>
                {totalJourneys.toLocaleString('en-GB')}
              </strong>
              {' '}journeys
            </span>

            <span>
              <strong>
                {overallCoverage === null
                  ? '—'
                  : `${overallCoverage.toFixed(1)}%`}
              </strong>
              {' '}arrival coverage
            </span>

          </div>

          {sampledDays > 0 ? (
            <>
              <DailyDelayChart records={records} />
              <DailyCoverageChart records={records} />
            </>
          ) : (
            <p>
              No sampled journeys in the selected date range.
            </p>
          )}

          <CoverageCalendar
            key={`${startDate}-${endDate}`}
            records={records}
          />

          <p className="historical-note">
            Gaps represent dates without sampled data or
            valid delay observations. Missing observations
            are not treated as zero delay or automatically
            classified as cancellations.
          </p>

        </>
      )}

    </section>
  )
}


export default HistoricalTrends