
export interface RouteStop {
  tiploc: string
  location_type: string
  scheduled_arrival?: string | null
  scheduled_departure?: string | null
  actual_arrival?: string | null
  actual_departure?: string | null
  estimated_arrival?: string | null
  estimated_departure?: string | null
  platform?: string | Record<string, string> | null
}

export interface RailService {
  rid: string
  uid: string
  service_date: string
  corridor: string
  origin_tiploc: string
  destination_tiploc: string
  observation_tiploc: string
  probability: number
  status: string
  arrival_delay_min: number | null
  late_10min: boolean | null
  features: {
    departure_delay_min: number
    scheduled_minutes_remaining: number
    stops_remaining: number
    scheduled_hour: number
    location: string
  }
  route: RouteStop[]
  current_destination: RouteStop | null
}

export interface HealthStatus {
  running: boolean
  last_message_at: string | null
  last_error: string | null
  predictions_in_memory: number
}

export async function getServices(
  limit = 100
): Promise<RailService[]> {
  const response = await fetch(
    `/api/services?limit=${limit}&status=active`
  )

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }

  const data: { services: RailService[] } =
    await response.json()

  return data.services
}

export async function getHealth(): Promise<HealthStatus> {
  const response = await fetch('/api/health')

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }

  return response.json()
}
