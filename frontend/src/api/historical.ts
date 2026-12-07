/**
 * API client and data types for historical railway analytics.
 */

export interface HistoricalCorridor {
  corridor_code: string
  corridor_name: string
  origin_crs: string
  destination_crs: string
  first_service_date: string | null
  last_service_date: string | null
  sampled_day_count: number
  sampled_days_of_week: number[] | null
  journey_count: number
  valid_arrival_coverage_pct: number | null
}

export interface JourneyMetrics {
  journey_count: number

  valid_departure_count: number
  valid_arrival_count: number
  valid_duration_count: number

  observed_departure_count: number
  observed_arrival_count: number
  complete_observation_count: number
  neither_observed_count: number

  missing_arrival_count: number
  missing_departure_count: number
  suspect_arrival_count: number
  suspect_departure_count: number

  valid_arrival_coverage_pct: number | null
  valid_departure_coverage_pct: number | null
  valid_duration_coverage_pct: number | null

  mean_scheduled_duration_min: number | null
  mean_paired_scheduled_duration_min: number | null
  mean_actual_duration_min: number | null
  mean_excess_duration_min: number | null

  mean_departure_delay_min: number | null
  mean_arrival_delay_min: number | null
  mean_delay_change_min: number | null

  median_arrival_delay_min: number | null
  p90_arrival_delay_min: number | null
  p95_arrival_delay_min: number | null
  p99_arrival_delay_min: number | null

  late_5min_count: number
  late_10min_count: number
  late_15min_count: number
  late_30min_count: number

  late_5min_pct: number | null
  late_10min_pct: number | null
  late_15min_pct: number | null
  late_30min_pct: number | null

  observed_under_5min_pct: number | null
}

export interface CorridorPerformance extends JourneyMetrics {
  corridor_code: string
  corridor_name: string
  origin_crs: string
  destination_crs: string
  first_service_date: string
  last_service_date: string
  sampled_day_count: number
}

export interface DailyPerformance extends JourneyMetrics {
  corridor_code: string
  service_date: string
  day_of_week: number
  day_name: string
}

export interface HourlyPerformance extends JourneyMetrics {
  corridor_code: string
  departure_hour: number
  sampled_day_count: number
}

export interface CoverageRecord {
  corridor_code: string
  corridor_name: string
  service_date: string
  day_of_week: number
  day_name: string

  has_historical_data: boolean
  journey_count: number

  observed_departure_count: number
  observed_arrival_count: number
  valid_arrival_count: number
  valid_duration_count: number
  missing_arrival_count: number

  valid_arrival_coverage_pct: number | null
  valid_departure_coverage_pct: number | null
  valid_duration_coverage_pct: number | null
}

export interface DateRange {
  startDate?: string
  endDate?: string
}

async function historicalRequest<T>(
  endpoint: string,
  params?: URLSearchParams,
  signal?: AbortSignal,
): Promise<T> {
  const query = params?.toString()

  const url =
    `/api/historical/${endpoint}` +
    (query ? `?${query}` : '')

  const response = await fetch(url, { signal })

  if (!response.ok) {
    if (response.status === 503) {
      throw new Error(
        'Historical analytics are temporarily unavailable.'
      )
    }

    throw new Error(
      `Historical API error: ${response.status}`
    )
  }

  return response.json()
}

function corridorParams(
  corridorCode: string,
  dateRange?: DateRange,
): URLSearchParams {
  const params = new URLSearchParams({
    corridor_code: corridorCode,
  })

  if (dateRange?.startDate) {
    params.set('start_date', dateRange.startDate)
  }

  if (dateRange?.endDate) {
    params.set('end_date', dateRange.endDate)
  }

  return params
}

export async function getHistoricalCorridors(
  signal?: AbortSignal,
): Promise<HistoricalCorridor[]> {
  const data = await historicalRequest<{
    corridors: HistoricalCorridor[]
  }>('corridors', undefined, signal)

  return data.corridors
}

export async function getHistoricalPerformance(
  corridorCode: string,
  signal?: AbortSignal,
): Promise<CorridorPerformance | null> {
  const data = await historicalRequest<{
    performance: CorridorPerformance | null
  }>(
    'performance',
    corridorParams(corridorCode),
    signal,
  )

  return data.performance
}

export async function getHistoricalDaily(
  corridorCode: string,
  dateRange?: DateRange,
  signal?: AbortSignal,
): Promise<DailyPerformance[]> {
  const data = await historicalRequest<{
    records: DailyPerformance[]
  }>(
    'daily',
    corridorParams(corridorCode, dateRange),
    signal,
  )

  return data.records
}

export async function getHistoricalHourly(
  corridorCode: string,
  signal?: AbortSignal,
): Promise<HourlyPerformance[]> {
  const data = await historicalRequest<{
    records: HourlyPerformance[]
  }>(
    'hourly',
    corridorParams(corridorCode),
    signal,
  )

  return data.records
}

export async function getHistoricalCoverage(
  corridorCode: string,
  dateRange?: DateRange,
  signal?: AbortSignal,
): Promise<CoverageRecord[]> {
  const data = await historicalRequest<{
    records: CoverageRecord[]
  }>(
    'coverage',
    corridorParams(corridorCode, dateRange),
    signal,
  )

  return data.records
}