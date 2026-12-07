import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'

import type {
  HourlyPerformance,
} from '../../api/historical'


const OUTCOME_COLOURS = {
  satisfactory: '#16a34a',
  late: '#dc2626',
  unknown: '#94a3b8',
}


interface HourlyChartRecord {
  hour: string
  journeyCount: number
  validArrivalCount: number
  sampledDayCount: number

  satisfactoryCount: number
  lateCount: number
  unknownCount: number

  satisfactoryPct: number
  latePct: number
  unknownPct: number

  conditionalLatePct: number | null
  coveragePct: number | null
}


function prepareChartData(
  records: HourlyPerformance[],
): HourlyChartRecord[] {

  return [...records]
    .sort((a, b) => a.departure_hour - b.departure_hour)
    .map(record => {

      const total = record.journey_count

      const satisfactory =
        record.valid_arrival_count -
        record.late_10min_count

      const late = record.late_10min_count

      const unknown =
        total - record.valid_arrival_count

      const percentage = (count: number) =>
        total > 0 ? 100 * count / total : 0

      return {
        hour: String(record.departure_hour)
          .padStart(2, '0') + ':00',

        journeyCount: total,
        validArrivalCount: record.valid_arrival_count,
        sampledDayCount: record.sampled_day_count,

        satisfactoryCount: satisfactory,
        lateCount: late,
        unknownCount: unknown,

        satisfactoryPct: percentage(satisfactory),
        latePct: percentage(late),
        unknownPct: percentage(unknown),

        conditionalLatePct: record.late_10min_pct,
        coveragePct: record.valid_arrival_coverage_pct,
      }
    })
}


function formatPercentage(
  value: number | null,
): string {
  return value === null
    ? '—'
    : `${value.toFixed(1)}%`
}


interface HourlyTooltipProps {
  active?: boolean
  payload?: readonly {
    payload?: HourlyChartRecord
  }[]
}


function HourlyTooltip({
  active,
  payload,
}: HourlyTooltipProps) {

  const record = payload?.[0]?.payload

  if (!active || !record) return null

  return (
    <div className="historical-chart-tooltip">

      <strong>
        Departures {record.hour}–{record.hour.slice(0, 2)}:59
      </strong>

      <p>
        {record.journeyCount.toLocaleString('en-GB')} journeys
        {' · '}
        {record.sampledDayCount} sampled days
      </p>

      <div className="chart-tooltip-row">
        <span>Less than 10 min late</span>
        <strong>
          {record.satisfactoryCount}
          {' '}
          ({formatPercentage(record.satisfactoryPct)})
        </strong>
      </div>

      <div className="chart-tooltip-row">
        <span>At least 10 min late</span>
        <strong>
          {record.lateCount}
          {' '}
          ({formatPercentage(record.latePct)})
        </strong>
      </div>

      <div className="chart-tooltip-row">
        <span>No valid arrival</span>
        <strong>
          {record.unknownCount}
          {' '}
          ({formatPercentage(record.unknownPct)})
        </strong>
      </div>

      <hr />

      <div className="chart-tooltip-row">
        <span>Late among valid arrivals</span>
        <strong>
          {formatPercentage(record.conditionalLatePct)}
        </strong>
      </div>

      <div className="chart-tooltip-row">
        <span>Arrival data coverage</span>
        <strong>
          {formatPercentage(record.coveragePct)}
        </strong>
      </div>

    </div>
  )
}


function HourlyOutcomesChart({
  records,
}: {
  records: HourlyPerformance[]
}) {

  const data = prepareChartData(records)

  if (data.length === 0) {
    return (
      <section className="historical-panel">
        <h2>Arrival outcomes by departure hour</h2>
        <p>No hourly performance data available.</p>
      </section>
    )
  }

  return (
    <section className="historical-panel">

      <h2>Arrival outcomes by departure hour</h2>

      <p className="historical-description">
        Historical arrival outcomes grouped by scheduled
        departure hour. Each bar represents all sampled
        journeys within that hour.
      </p>

      <div className="historical-chart-container">

        <ResponsiveContainer width="100%" height="100%">

          <BarChart
            data={data}
            margin={{
              top: 10,
              right: 10,
              left: 0,
              bottom: 5,
            }}
            barCategoryGap="18%"
          >

            <CartesianGrid
              strokeDasharray="3 3"
              vertical={false}
              stroke="#e2e8f0"
            />

            <XAxis
              dataKey="hour"
              tick={{ fontSize: 12, fill: '#64748b' }}
              tickLine={false}
              minTickGap={12}
            />

            <YAxis
              domain={[0, 100]}
              ticks={[0, 25, 50, 75, 100]}
              tickFormatter={value => `${value}%`}
              tick={{ fontSize: 12, fill: '#64748b' }}
              tickLine={false}
              width={48}
            />

            <Tooltip
              content={<HourlyTooltip />}
              cursor={{ fill: '#f1f5f9' }}
            />

            <Legend
              wrapperStyle={{ fontSize: '12px' }}
              iconType="square"
            />

            <Bar
              dataKey="satisfactoryPct"
              name="Less than 10 min late"
              stackId="outcomes"
              fill={OUTCOME_COLOURS.satisfactory}
              isAnimationActive={false}
            />

            <Bar
              dataKey="latePct"
              name="At least 10 min late"
              stackId="outcomes"
              fill={OUTCOME_COLOURS.late}
              isAnimationActive={false}
            />

            <Bar
              dataKey="unknownPct"
              name="No valid arrival"
              stackId="outcomes"
              fill={OUTCOME_COLOURS.unknown}
              isAnimationActive={false}
            />

          </BarChart>

        </ResponsiveContainer>

      </div>

      <p className="historical-note">
        Hover over or tap a bar to explore the underlying
        journey counts, punctuality and observation coverage.
        Hours without sampled journeys are omitted.
        Results represent the full historical sample for
        the selected corridor.
      </p>

    </section>
  )
}


export default HourlyOutcomesChart