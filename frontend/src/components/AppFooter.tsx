type DataMode = "licensed" | "synthetic";

interface AppFooterProps {
  dataMode: DataMode;
}

export default function AppFooter({
  dataMode,
}: AppFooterProps) {
  const isSynthetic = dataMode === "synthetic";

  return (
    <footer className="app-footer">
      <div className="app-footer-attribution">
        {isSynthetic ? (
          <p>
            RailPulse demonstration using independently
            generated synthetic railway data.
          </p>
        ) : (
          <p>
            Railway data supplied by Rail Delivery Group
            (National Rail) through the Rail Data Marketplace.
          </p>
        )}

        <p>
          RailPulse is an independent research and
          development project.
        </p>
      </div>

      <details className="app-footer-details">
        <summary>
          Data sources, methodology and limitations
        </summary>

        <div className="app-footer-information">
          <h3>Data sources</h3>

          {isSynthetic ? (
            <p>
              This demonstration uses synthetic observations.
              These do not represent actual railway services,
              historical railway performance or live travel
              information.
            </p>
          ) : (
            <>
              <p>
                Historical railway observations are obtained
                from the Historical Service Performance (HSP)
                API. Real-time railway information is obtained
                from the Darwin feed.
              </p>

              <p>
                Both sources are supplied through the Rail
                Data Marketplace. Access to actual railway
                information is subject to applicable data
                licensing and access restrictions.
              </p>
            </>
          )}

          <h3>Historical analytics</h3>

          <p>
            Historical statistics are calculated independently
            by RailPulse. Observation coverage may vary between
            services, corridors and operating periods.
          </p>

          <p>
            Missing observations do not necessarily indicate
            that a service was cancelled or failed to complete
            its journey.
          </p>

          <h3>Experimental predictions</h3>

          <p>
            Delay predictions are generated using experimental
            statistical and machine learning models.
            Predictions are probabilistic estimates rather
            than guaranteed future outcomes.
          </p>

          <h3>Accuracy and limitations</h3>

          <p>
            Railway information and analytical outputs are
            provided on an as-is basis and may be incomplete,
            inaccurate or delayed.
          </p>

          <p>
            RailPulse is not an official railway travel
            information service. Its outputs should not be
            relied upon for operational, safety-critical or
            travel decisions.
          </p>

          {!isSynthetic && (
            <p>
              RailPulse is not endorsed by or affiliated with
              Rail Delivery Group, National Rail or the Rail
              Data Marketplace.
            </p>
          )}
        </div>
      </details>

      <p className="app-footer-disclaimer">
        Experimental analytics and predictions — not official
        travel information.
      </p>
    </footer>
  );
}