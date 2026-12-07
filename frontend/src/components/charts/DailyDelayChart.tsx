import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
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


function DailyDelayChart({
  records,
}: {
  records: DailyTrendRecord[]
}) {

  return (
    <div className="historical-trend-chart">

      <h3>Daily arrival delays</h3>

      <p className="historical-description">
        Mean and median arrival delay among journeys
        with valid arrival observations.
      </p>

      <div className="historical-chart-container">

        <ResponsiveContainer width="100%" height="100%">

            <LineChart
              data={records}
              syncId="historical-daily-trends"
              syncMethod="value"
              margin={{
                top: 10,
                right: 15,
                left: 0,
                bottom: 5,
              }}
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
              padding={{ left: 5, right: 5 }}
            />

            <YAxis
              tickFormatter={value => `${value}m`}
              tick={{ fontSize: 12, fill: '#64748b' }}
              width={48}
              tickLine={false}
            />

            <ReferenceLine
              y={0}
              stroke="#94a3b8"
              strokeDasharray="4 4"
            />

            <Tooltip
              labelFormatter={value =>
                formatDate(String(value))
              }
              formatter={value =>
                typeof value === 'number'
                  ? `${value.toFixed(1)} min`
                  : '—'
              }
            />

            <Legend
              wrapperStyle={{ fontSize: '12px' }}
            />

            <Line
              type="linear"
              dataKey="meanDelay"
              name="Mean arrival delay"
              stroke="#2563eb"
              strokeWidth={2}
              dot={{ r: 2.5 }}
              activeDot={{ r: 5 }}
              connectNulls={false}
              isAnimationActive={false}
            />

            <Line
              type="linear"
              dataKey="medianDelay"
              name="Median arrival delay"
              stroke="#0d9488"
              strokeWidth={2}
              dot={{ r: 2.5 }}
              activeDot={{ r: 5 }}
              connectNulls={false}
              isAnimationActive={false}
            />

          </LineChart>

        </ResponsiveContainer>

      </div>

    </div>
  )
}


export default DailyDelayChart