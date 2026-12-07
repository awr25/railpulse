import { useState } from 'react'

import type {
  DailyTrendRecord,
} from '../HistoricalTrends'


const DAY_MS = 24 * 60 * 60 * 1000

const WEEKDAYS = [
  'Mon', 'Tue', 'Wed', 'Thu',
  'Fri', 'Sat', 'Sun',
]


function parseDate(value: string): Date {
  return new Date(`${value}T00:00:00Z`)
}


function dateKey(date: Date): string {
  return date.toISOString().slice(0, 10)
}


function formatDate(value: string): string {
  return parseDate(value).toLocaleDateString(
    'en-GB',
    {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
      timeZone: 'UTC',
    },
  )
}


function mondayOfWeek(date: Date): Date {

  const offset = (date.getUTCDay() + 6) % 7

  return new Date(
    date.getTime() - offset * DAY_MS
  )
}


function coverageClass(
  record: DailyTrendRecord,
): string {

  if (!record.hasHistoricalData) {
    return 'calendar-unsampled'
  }

  if (record.coverage === null) {
    return 'calendar-unavailable'
  }

  if (record.coverage >= 90) {
    return 'calendar-high'
  }

  if (record.coverage >= 70) {
    return 'calendar-medium'
  }

  return 'calendar-low'
}


function describeRecord(
  record: DailyTrendRecord,
): string {

  const date = formatDate(record.date)

  if (!record.hasHistoricalData) {
    return `${date}: no sampled data`
  }

  const coverage = record.coverage === null
    ? 'unavailable'
    : `${record.coverage.toFixed(1)}%`

  return (
    `${date}: ${record.journeyCount} journeys, ` +
    `${record.validArrivalCount} valid arrivals, ` +
    `${coverage} coverage`
  )
}


function CoverageCalendar({
  records,
}: {
  records: DailyTrendRecord[]
}) {

  const [selectedDate, setSelectedDate] =
    useState<string | null>(null)

  if (records.length === 0) return null

  const sortedRecords = [...records].sort(
    (a, b) => a.date.localeCompare(b.date)
  )

  const firstDate = parseDate(
    sortedRecords[0].date
  )

  const lastDate = parseDate(
    sortedRecords[sortedRecords.length - 1].date
  )

  const calendarStart = mondayOfWeek(firstDate)

  const weekCount = Math.floor(
    (lastDate.getTime() -
      calendarStart.getTime()) /
    (7 * DAY_MS)
  ) + 1

  const recordsByDate = new Map(
    records.map(record => [record.date, record])
  )

  const weeks = Array.from(
    { length: weekCount },
    (_, weekIndex) => {

      return Array.from(
        { length: 7 },
        (_, dayIndex) => {

          const date = new Date(
            calendarStart.getTime() +
            (weekIndex * 7 + dayIndex) * DAY_MS
          )

          const key = dateKey(date)

          return {
            date,
            key,
            record: recordsByDate.get(key),
          }
        },
      )
    },
  )

  const monthLabels = weeks.map(
    (week, index) => {

      const firstOfMonth = week.find(
        day => day.date.getUTCDate() === 1 &&
          day.record !== undefined
      )

      const labelDate = index === 0
        ? firstDate
        : firstOfMonth?.date

      return labelDate
        ? labelDate.toLocaleDateString(
            'en-GB',
            {
              month: 'short',
              timeZone: 'UTC',
            },
          )
        : ''
    },
  )

  const selectedRecord = selectedDate
    ? recordsByDate.get(selectedDate)
    : undefined

  return (
    <div className="historical-trend-chart">

      <h3>Historical data coverage calendar</h3>

      <p className="historical-description">
        Daily sampling and arrival observation coverage
        across the selected date range.
      </p>

      <div className="coverage-calendar-scroll">

        <div
          className="coverage-calendar-grid"
          style={{
            gridTemplateColumns:
              `40px repeat(${weekCount}, 18px)`,
          }}
        >

          {/* Month labels */}

          <div />

          {monthLabels.map((label, index) => (
            <div
              className="calendar-month"
              key={`month-${index}`}
            >
              {label}
            </div>
          ))}

          {/* Calendar rows */}

          {WEEKDAYS.map((weekday, dayIndex) => (

            <div
              className="calendar-row"
              key={weekday}
            >

              <div className="calendar-weekday">
                {weekday}
              </div>

              {weeks.map((week, weekIndex) => {

                const day = week[dayIndex]
                const record = day.record

                if (!record) {
                  return (
                    <div
                      className="calendar-empty"
                      key={day.key}
                    />
                  )
                }

                return (
                  <button
                    type="button"
                    key={`${weekIndex}-${day.key}`}
                    className={
                      `calendar-cell ` +
                      coverageClass(record) +
                      (selectedDate === day.key
                        ? ' calendar-selected'
                        : '')
                    }
                    title={describeRecord(record)}
                    aria-label={describeRecord(record)}
                    aria-pressed={
                      selectedDate === day.key
                    }
                    onClick={() =>
                      setSelectedDate(day.key)
                    }
                  />
                )
              })}

            </div>
          ))}

        </div>

      </div>

      <div className="coverage-legend">

        <span>
          <i className="calendar-unsampled" />
          No sampled data
        </span>

        <span>
          <i className="calendar-low" />
          Below 70%
        </span>

        <span>
          <i className="calendar-medium" />
          70% to &lt;90%
        </span>

        <span>
          <i className="calendar-high" />
          90% or more
        </span>

        {records.some(record =>
          record.hasHistoricalData &&
          record.coverage === null
        ) && (
          <span>
            <i className="calendar-unavailable" />
            Coverage unavailable
          </span>
        )}

      </div>

      <div
        className="calendar-date-detail"
        aria-live="polite"
      >

        {selectedRecord ? (

          <>

            <strong>
              {formatDate(selectedRecord.date)}
            </strong>

            {selectedRecord.hasHistoricalData ? (

              <div className="calendar-detail-metrics">

                <span>
                  {selectedRecord.journeyCount}
                  {' '}sampled journeys
                </span>

                <span>
                  {selectedRecord.validArrivalCount}
                  {' '}valid arrivals
                </span>

                <span>
                  {selectedRecord.coverage === null
                    ? 'Unavailable'
                    : `${selectedRecord.coverage.toFixed(1)}%`}
                  {' '}coverage
                </span>

              </div>

            ) : (

              <p>No sampled data for this date.</p>

            )}

          </>

        ) : (

          <span>
            Select a date to view its coverage details.
          </span>

        )}

      </div>

      <p className="historical-note">
        Unsampled dates indicate gaps in the historical
        dataset, not an absence of railway services.
      </p>

    </div>
  )
}


export default CoverageCalendar