# RailPulse Frontend

## 1. Overview

The RailPulse frontend provides an interactive interface for live railway delay predictions and historical railway performance analysis.

It is implemented using React, TypeScript, Vite and Recharts.

The frontend accesses the RailPulse FastAPI backend through HTTP endpoints and does not connect directly to the operational or analytical databases.

## 2. Application features

### Live predictions

The live dashboard presents active railway services and their predicted probabilities of arriving at the selected destination at least ten minutes late.

Features include corridor selection, service selection, calling-point information and periodically refreshed predictions.

### Historical analytics

The historical dashboard presents:

- Corridor-level performance summaries.
- Arrival delay summary statistics, percentiles and lateness outcomes.
- Observation completeness.
- Matched scheduled and actual journey durations.
- Performance by scheduled departure hour.
- Daily delay and coverage trends.
- Interactive calendar-based coverage visualisation.

Historical performance metrics explicitly distinguish valid observations from missing or suspect observations.

See the [historical analytical methodology](../docs/historical_analytics.md) for metric definitions and statistical interpretation.

## 3. Technology stack

| Technology | Purpose |
|---|---|
| React | Component-based user interface |
| TypeScript | Static typing and API response definitions |
| Vite | Development server and production bundling |
| Recharts | Interactive analytical visualisations |
| ESLint | Static code quality checks |
| CSS | Responsive layout and application styling |

The validated development environment uses Node.js 22.22.1 and npm 9.2.0.

Dependency versions are defined in `package.json` and resolved through `package-lock.json`.

## 4. Installation and development

From the frontend directory:

```bash
npm ci
```

Start the development server:

```bash
npm run dev
```

The application is available at:

```text
http://localhost:5174
```

The FastAPI backend should be running on port 8001.

See the [development guide](../docs/development.md) for backend startup instructions, including historical-only operation and the credential-free synthetic dashboard workflow in section 4.6.

A fresh checkout does not include licensed railway data or trained model artefacts. Build the independent synthetic warehouse using the [analytical warehouse guide](../analytics/README.md#67-build-and-test-using-synthetic-data), then start the backend with that database path and `RAILPULSE_ENABLE_LIVE=false`. Select Historical analysis in the application. The current default live view may contain no services.

## 5. Source structure

```text
src/
├── api/
│   ├── historical.ts
│   └── railpulse.ts
├── components/
│   ├── AppFooter.tsx
│   ├── LiveDashboard.tsx
│   ├── HistoricalDashboard.tsx
│   ├── HistoricalTrends.tsx
│   └── charts/
│       ├── CoverageCalendar.tsx
│       ├── DailyCoverageChart.tsx
│       ├── DailyDelayChart.tsx
│       └── HourlyOutcomesChart.tsx
├── App.tsx
├── App.css
├── HistoricalDashboard.css
├── index.css
└── main.tsx
```

### Application shell

`App.tsx` provides the shared application header, navigation between the live and historical dashboards, and the shared footer.

`AppFooter.tsx` presents data-source attribution, methodology and limitations. It accepts a licensed or synthetic data mode, but the application currently passes a fixed licensed mode. Automatic data-mode selection and capability-aware navigation remain planned work. The footer is presentation only, not an access-control mechanism.

The historical dashboard is loaded lazily, reducing the JavaScript required for the initial live dashboard.

### Dashboard components

| Component | Responsibility |
|---|---|
| `AppFooter` | Data attribution, methodology and limitations |
| `LiveDashboard` | Live services, corridor filtering and prediction display |
| `HistoricalDashboard` | Corridor selection, summary metrics and hourly analysis |
| `HistoricalTrends` | Date-range selection, daily trends and coverage analysis |
| `HourlyOutcomesChart` | Arrival outcomes by scheduled departure hour |
| `DailyDelayChart` | Daily mean and median arrival delays |
| `DailyCoverageChart` | Daily observation completeness |
| `CoverageCalendar` | Interactive calendar-based sampling and observation coverage |

### API clients

`api/railpulse.ts` defines live service response types and API requests.

`api/historical.ts` defines historical analytical response types and API requests.

Centralising these interfaces reduces duplication and separates HTTP communication from presentation components.

## 6. API integration

The frontend uses relative API paths beginning with `/api`.

The Vite development proxy forwards these requests to:

```text
http://127.0.0.1:8001
```

The `/api` prefix is removed before forwarding.

For example:

```text
Browser request:
    /api/historical/corridors

Backend request:
    http://127.0.0.1:8001/historical/corridors
```

The principal backend endpoints are:

| Endpoint | Purpose |
|---|---|
| `/health` | Application and live consumer health |
| `/services` | Live railway service predictions |
| `/services/{rid}` | Individual service details |
| `/historical/corridors` | Available historical corridors |
| `/historical/performance` | Overall corridor performance |
| `/historical/hourly` | Performance by departure hour |
| `/historical/daily` | Daily performance metrics |
| `/historical/coverage` | Historical sampling and observation coverage |

The frontend does not require direct access to railway API credentials.

## 7. Data fetching and application state

The live dashboard periodically refreshes service information while mounted.

Historical data is retrieved when the selected corridor or relevant date range changes.

Historical requests use abort signals to cancel obsolete requests when selections change or components are unmounted.

Loading and error states are presented within the relevant dashboard.

The historical dashboard separates overall corridor summaries from date-filtered daily analysis.

Changing the daily analysis date range does not currently recalculate the overall summary or hourly performance metrics.

## 8. Visualisation principles

The historical dashboard is designed to communicate both railway performance and the limitations of the available observations.

Key principles include:

- Distinguishing observed punctuality from missing outcomes.
- Displaying observation coverage alongside performance metrics.
- Preserving gaps on unsampled dates.
- Avoiding interpretation of missing observations as on-time arrivals.
- Using matched observations when comparing scheduled and actual journey durations.
- Supporting both desktop and mobile layouts.

The coverage calendar distinguishes unsampled dates from sampled dates with incomplete observations.

## 9. Quality checks

Run the following commands before committing frontend changes:

```bash
npm audit

npm run lint

npm run build
```

| Command | Purpose |
|---|---|
| `npm audit` | Identify reported dependency vulnerabilities |
| `npm run lint` | Run ESLint checks |
| `npm run build` | Compile TypeScript and build production assets |
| `npm run preview` | Preview the compiled application locally |

The production build is written to `dist/`.

The dependency audit, lint and build checks passed at the validated development baseline, with no vulnerabilities reported. The implemented `.github/workflows/frontend-ci.yml` workflow runs dependency installation, audit, lint and build checks. Reverify after dependency or source changes.

Automated browser and component tests are not currently configured.

## 10. Production build

Create the production frontend:

```bash
npm ci

npm run build
```

Preview the compiled application:

```bash
npm run preview
```

The preview server is intended for local build validation rather than production hosting.

The compiled frontend can be served by a static web server.

Production hosting must also provide the `/api` routing expected by the application. The Vite development proxy is not embedded in the compiled frontend assets.

Public synthetic demonstrations and restricted licensed-data operation require explicit data-environment configuration. Applicable access policies must be enforced by the server and deployment infrastructure, not by hiding frontend controls. Railway credentials must never be embedded in browser assets. See the [data sources, licensing and publication policy](../docs/data_sources_and_licensing.md).

## 11. Future development

Potential frontend extensions include:

- Capability-aware navigation, automatic data-mode labelling and improved presentation of historical-only operation.
- Automated component and browser tests.
- Additional historical filtering and comparison capabilities.
- Station-level and segment-level analytical visualisations.
- Model calibration and prediction performance dashboards.
- Natural language analytical queries.
- Further accessibility and responsive layout improvements.

For the wider project roadmap, see the [main RailPulse README](../README.md).
