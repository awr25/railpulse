import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ResponsiveContainer,
} from 'recharts'

import type {
  DailyTrendRecord,
} from '../HistoricalTrends'


function formatDate(value: string): string {

  return new Date(`${value}T00:00:00Z`)
    .toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      timeZone: 'UTC',
    })
}


function coverageColour(
  coverage: number | null,
): string {

  if (coverage === null) return '#e2e8f0'
  if (coverage >= 90) return '#16a34a'
  if (coverage >= 70) return '#d97706'

  return '#dc2626'
}


interface CoverageTooltipProps {
  active?: boolean
  payload?: readonly {
    payload?: DailyTrendRecord
  }[]
}


function CoverageTooltip({
  active,
  payload,
}: CoverageTooltipProps) {

  const record = payload?.[0]?.payload

  if (!active || !record) return null

  return (
    <div className="historical-chart-tooltip">

      <strong>{formatDate(record.date)}</strong>

      {!record.hasHistoricalData ? (

        <p>No sampled data</p>

      ) : (

        <>

          <div className="chart-tooltip-row">
            <span>Sampled journeys</span>
            <strong>{record.journeyCount}</strong>
          </div>

          <div className="chart-tooltip-row">
            <span>Valid arrivals</span>
            <strong>{record.validArrivalCount}</strong>
          </div>

          <div className="chart-tooltip-row">
            <span>Without valid arrival</span>
            <strong>
              {record.journeyCount -
                record.validArrivalCount}
            </strong>
          </div>

          <hr />

          <div className="chart-tooltip-row">
            <span>Arrival coverage</span>
            <strong>
              {record.coverage === null
                ? '—'
                : `${record.coverage.toFixed(1)}%`}
            </strong>
          </div>

        </>
      )}

    </div>
  )
}


function DailyCoverageChart({
  records,
}: {
  records: DailyTrendRecord[]
}) {

  return (
    <div className="historical-trend-chart">

      <h3>Daily arrival observation coverage</h3>

      <p className="historical-description">
        Percentage of sampled journeys with valid
        arrival observations.
      </p>

      <div className="historical-chart-container">

        <ResponsiveContainer width="100%" height="100%">

            <BarChart
              data={records}
              syncId="historical-daily-trends"
              syncMethod="value"
              margin={{
                top: 10,
                right: 15,
                left: 0,
                bottom: 5,
              }}
            barCategoryGap="20%"
          >

            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              stroke="#e2e8f0"
            />

            <XAxis
              dataKey="date"
              tickFormatter={formatDate}
              tick={{ fontSize: 11, fill: '#64748b' }}
              minTickGap={30}
              tickLine={false}
            />

            <YAxis
              domain={[0, 100]}
              ticks={[0, 25, 50, 75, 100]}
              tickFormatter={value => `${value}%`}
              tick={{ fontSize: 12, fill: '#64748b' }}
              width={48}
              tickLine={false}
            />

            <ReferenceLine
              y={90}
              stroke="#64748b"
              strokeDasharray="4 4"
            />

            <Tooltip
              content={<CoverageTooltip />}
              cursor={{ fill: '#f1f5f9' }}
            />

            <Bar
              dataKey="coverage"
              name="Arrival coverage"
              isAnimationActive={false}
              maxBarSize={40}
            >

              {records.map(record => (
                <Cell
                  key={record.date}
                  fill={coverageColour(record.coverage)}
                />
              ))}

            </Bar>

          </BarChart>

        </ResponsiveContainer>

      </div>

      <div className="coverage-legend">

        <span>
          <i style={{ background: '#16a34a' }} />
          90% or more
        </span>

        <span>
          <i style={{ background: '#d97706' }} />
          70% to &lt;90%
        </span>

        <span>
          <i style={{ background: '#dc2626' }} />
          Below 70%
        </span>

      </div>

      <p className="historical-note">
        Coverage thresholds are indicative visual guides,
        not statistical tests of representativeness.
      </p>

    </div>
  )
}


export default DailyCoverageChart