import { lazy, Suspense, useState } from 'react'

import LiveDashboard from './components/LiveDashboard'

import AppFooter from "./components/AppFooter";

import './App.css'

const HistoricalDashboard = lazy(
  () => import('./components/HistoricalDashboard')
)


type DashboardView = 'live' | 'historical'


function App() {
  const [view, setView] =
    useState<DashboardView>('live')

  return (
    <div className="app">

      <header className="header">
        <h1>🚆 RailPulse</h1>

        <p>
          Railway delay predictions and historical analytics
        </p>
      </header>

      <nav
        className="dashboard-navigation"
        aria-label="Dashboard navigation"
      >

        <button
          type="button"
          className={
            view === 'live' ? 'active' : ''
          }
          aria-pressed={view === 'live'}
          onClick={() => setView('live')}
        >
          Live predictions
        </button>

        <button
          type="button"
          className={
            view === 'historical' ? 'active' : ''
          }
          aria-pressed={view === 'historical'}
          onClick={() => setView('historical')}
        >
          Historical analysis
        </button>

      </nav>

      {view === 'live' ? (
        <LiveDashboard />
      ) : (
        <Suspense
          fallback={
            <div className="dashboard-loading">
              Loading historical analytics…
            </div>
          }
        >
          <HistoricalDashboard />
        </Suspense>
      )}

      <AppFooter dataMode="licensed" />

    </div>
  )
}


export default App