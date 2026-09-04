import { Route, Routes } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import SimBar from './components/SimBar'
import Dashboard from './pages/Dashboard'
import History from './pages/History'
import Portfolio from './pages/Portfolio'
import Simulation from './pages/Simulation'
import Trade from './pages/Trade'
import Watchlist from './pages/Watchlist'

export default function App() {
  return (
    <div className="layout">
      <Sidebar />
      <div className="main-col">
        <SimBar />
        <main className="main">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/trade" element={<Trade />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/watchlist" element={<Watchlist />} />
            <Route path="/history" element={<History />} />
            <Route path="/simulation" element={<Simulation />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
