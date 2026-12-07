
import { useEffect, useState } from 'react'
import { getServices, type RailService } from '../api/railpulse'

const STATION_NAMES: Record<string, string> = {
  CAMBDGE: 'Cambridge',
  CAMBSTH: 'Cambridge South',
  FOXTON: 'Foxton',
  SHPRTH: 'Shepreth',
  MELDRTH: 'Meldreth',
  ROYSTON: 'Royston',
  ASHWELC: 'Ashwell & Morden',
  BALDOCK: 'Baldock',
  LTCE: 'Letchworth Garden City',
  HITCHIN: 'Hitchin',
  STEVNGE: 'Stevenage',
  KNEBWTH: 'Knebworth',
  WLMRGRN: 'Welwyn Garden City',
  WLMYNGC: 'Welwyn Garden City',
  HATFILD: 'Hatfield',
  POTRSBR: 'Potters Bar',
  ALEXNDP: 'Alexandra Palace',
  FNPK: 'Finsbury Park',
  KNGX: "London King's Cross",

  EDINBUR: 'Edinburgh Waverley',
  DUNBAR: 'Dunbar',
  ALNMOTH: 'Alnmouth',
  NWCSTLE: 'Newcastle',
  DRHM: 'Durham',
  DLTN: 'Darlington',
  YORK: 'York',
  DONC: 'Doncaster',
  GTHM: 'Grantham',
  PBRO: 'Peterborough',
  BRWCKUT: 'Berwick-upon-Tweed',
  MRPTHRP: 'Morpeth',
  RTFD: 'Retford',
  NEWANG: 'Newark North Gate',
}

function stationName(tiploc: string) {
  return STATION_NAMES[tiploc] ?? tiploc
}

function hasActualTime(stop: RailService['route'][number]) {
  return Boolean(stop.actual_arrival || stop.actual_departure)
}

function probabilityLevel(probability: number): string {
  if (probability < 0.5) return 'low'
  if (probability <= 0.75) return 'medium'
  return 'high'
}

function LiveDashboard() {
  const [services, setServices] = useState<RailService[]>([])
  const [selectedRid, setSelectedRid] = useState<string | null>(null)
  const [selectedCorridor, setSelectedCorridor] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function loadServices() {
      try {
        const data = await getServices(100)

        if (cancelled) return

        setServices(data)
        setError(null)

        // Keep the selected train if it is still available.
        // Otherwise select the first available service.
        setSelectedRid(previousRid => {
          if (previousRid && data.some(s => s.rid === previousRid)) {
            return previousRid
          }
          return data[0]?.rid ?? null
        })
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : 'Unable to load services'
          )
        }
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    // Initial fetch
    void loadServices()

    // Refresh every 30 seconds
    const interval = window.setInterval(() => {
      void loadServices()
    }, 30_000)

    return () => {
      cancelled = true
      window.clearInterval(interval)
    }
  }, [])

  // Build corridor options dynamically from API data
  const corridors = [...new Set(services.map(s => s.corridor))].sort()

  // Show only services belonging to the selected corridor
  const filteredServices = services.filter(
    s => selectedCorridor === 'all' || s.corridor === selectedCorridor
  )

  // Preserve the selected train if visible;
  // otherwise display the first train in the filtered list
  const selected = filteredServices.find(s => s.rid === selectedRid)
    ?? filteredServices[0]

  function originDeparture(service: RailService) {
    return service.route[0]?.scheduled_departure ?? '—'
  }

  function destinationArrival(service: RailService) {
    return service.current_destination?.scheduled_arrival ?? '—'
  }
  function predictionObservation(service: RailService) {
    const stop = service.route.find(
      s => s.tiploc === service.observation_tiploc
    )

    return {
      station: stationName(service.observation_tiploc),
      scheduled: stop?.scheduled_departure ?? '—',
      actual: stop?.actual_departure ?? '—',
    }
  }
  return (
    <div className="live-dashboard">

      {loading && <p>Loading live services…</p>}
      {error && <p className="error">{error}</p>}

      {!loading && !error && (
        <main className="layout">

          <section className="service-list">
            <h2>Available trains</h2>

            <label className="filter-label" htmlFor="corridor-filter">
              Corridor
            </label>

            <select
              id="corridor-filter"
              className="corridor-select"
              value={selectedCorridor}
              onChange={e => {
                setSelectedCorridor(e.target.value)
                setSelectedRid(null)
              }}
            >
              <option value="all">All corridors</option>

              {corridors.map(corridor => (
                <option key={corridor} value={corridor}>
                  {corridor}
                </option>
              ))}
            </select>

            <p>{filteredServices.length} services</p>

            {/* List of trains for the selected corridor */}

            {filteredServices.map(service => (
              <button
                key={`${service.rid}-${service.corridor}`}
                className={
                  'service-card ' +
                  (service.rid === selected?.rid ? 'selected' : '')
                }
                onClick={() => setSelectedRid(service.rid)}
              >
                <div className="service-card-header">
                  <span className="service-departure">
                    {originDeparture(service)}
                  </span>

                  <span
                    className={`service-risk risk-${probabilityLevel(service.probability)}`}
                  >
                    {(service.probability * 100).toFixed(0)}% risk
                  </span>
                </div>

                <span className="service-route">
                  {service.corridor.replace(' -> ', ' → ')}
                </span>

                <span className="service-arrival">
                  Scheduled arrival {destinationArrival(service)}
                </span>
              </button>
            ))}


          </section>

          <section className="prediction-panel">
            {selected ? (
              <>
                <h2>{selected.corridor}</h2>

                <p className="service-time">
                  {originDeparture(selected)} → {destinationArrival(selected)}
                </p>
                <div className="prediction-context">
                  <span className="prediction-context-label">
                    Latest prediction based on
                  </span>

                  <strong>
                    {predictionObservation(selected).station}
                  </strong>

                  <span>
                    Scheduled departure: {predictionObservation(selected).scheduled}
                    {' · '}
                    Actual departure: {predictionObservation(selected).actual}
                  </span>
                </div>
                <div className={`prediction risk-${probabilityLevel(selected.probability)}`}>
                  <p>
                    Probability of arriving at least 10 minutes late at{' '}
                    <strong>{stationName(selected.destination_tiploc)}</strong>
                  </p>

                  <div className="probability">
                    {(selected.probability * 100).toFixed(1)}%
                  </div>

                  <div className="probability-bar">
                    <div
                      className="probability-fill"
                      style={{
                        width: `${selected.probability * 100}%`
                      }}
                    />
                  </div>
                </div>

                <div className="details">
                  <div>
                    <span>Delay at observation point</span>
                    <strong>
                      {selected.features.departure_delay_min} min
                    </strong>
                  </div>

                  <div>
                    <span>Scheduled arrival</span>
                    <strong>{destinationArrival(selected)}</strong>
                  </div>
                  <div>
                    <span>Estimated arrival</span>
                    <strong>
                      {selected.current_destination?.actual_arrival
                        ?? selected.current_destination?.estimated_arrival
                        ?? '—'}
                    </strong>
                  </div>
                  <div>
                    <span>Remaining scheduled journey time</span>
                    <strong>
                      {selected.features.scheduled_minutes_remaining} min
                    </strong>
                  </div>

                  <div>
                    <span>Status</span>
                    <strong>{selected.status}</strong>
                  </div>
                </div>

                <div className="calling-points">
                  <h3>Calling points</h3>
                  <table className="calling-points-table">
                    <thead>
                      <tr>
                        <th>Station</th>
                        <th>Scheduled arrival</th>
                        <th>Scheduled departure</th>
                        <th>Actual / estimated</th>
                      </tr>
                    </thead>

                    <tbody>
                      {selected.route.map((stop, index) => {
                        const isObservation =
                          stop.tiploc === selected.observation_tiploc

                        // For the corridor destination, use the latest
                        // destination data if available.
                        const isDestination =
                          stop.tiploc === selected.destination_tiploc

                        const isCompleted = isDestination
                          ? Boolean(
                              selected.current_destination?.actual_arrival ??
                              stop.actual_arrival
                            )
                          : hasActualTime(stop)

                        const stopStatus = isObservation
                          ? 'prediction'
                          : isCompleted
                            ? 'completed'
                            : 'upcoming'

                        const current = isDestination
                          ? selected.current_destination
                          : null

                        const actualArrival =
                          current?.actual_arrival ?? stop.actual_arrival

                        const actualDeparture =
                          current?.actual_departure ?? stop.actual_departure

                        const estimatedArrival =
                          current?.estimated_arrival ?? stop.estimated_arrival

                        const estimatedDeparture =
                          current?.estimated_departure ?? stop.estimated_departure

                        // Display departure for intermediate stops,
                        // arrival for the corridor destination.
                        const showArrival = isDestination ||
                          !stop.scheduled_departure

                        const actual = showArrival
                          ? actualArrival
                          : actualDeparture

                        const estimated = showArrival
                          ? estimatedArrival
                          : estimatedDeparture

                        const observed = actual ?? estimated ?? '—'

                        return (
                          <tr
                            key={`${stop.tiploc}-${index}`}
                            className={`calling-point-${stopStatus}`}
                          >
                            <td>
                              <span className="station-name">
                                {stationName(stop.tiploc)}
                              </span>

                              {isObservation && (
                                <span className="observation-label">
                                  Latest prediction point
                                </span>
                              )}

                              {!isObservation && isCompleted && (
                                <span className="completed-label">
                                  Actual time recorded
                                </span>
                              )}

                              {!isObservation && !isCompleted && (
                                <span className="upcoming-label">
                                  No actual time yet
                                </span>
                              )}
                            </td>

                            <td>{stop.scheduled_arrival ?? '—'}</td>
                            <td>{stop.scheduled_departure ?? '—'}</td>

                            <td>
                              {observed}

                              {actual && (
                                <span className="time-label">
                                  {showArrival ? 'Arrival' : 'Departure'} · Actual
                                </span>
                              )}

                              {!actual && estimated && (
                                <span className="time-label">
                                  {showArrival ? 'Arrival' : 'Departure'} · Estimated
                                </span>
                              )}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>

                <p className="disclaimer">
                  Experimental machine-learning prediction.
                  Not an official railway forecast.
                </p>
              </>
            ) : (
              <p>No service selected.</p>
            )}
          </section>

        </main>
      )}
    </div>
  )
}

export default LiveDashboard
