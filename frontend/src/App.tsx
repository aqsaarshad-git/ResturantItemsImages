import { useEffect, useState } from 'react'
import { api, type Status } from './api'
import Home from './Home'
import MenuView from './MenuView'
import './App.css'

function parseHash(): number | null {
  const m = window.location.hash.match(/^#\/menu\/(\d+)/)
  return m ? Number(m[1]) : null
}

export default function App() {
  const [menuId, setMenuId] = useState<number | null>(parseHash)
  const [status, setStatus] = useState<Status | null>(null)

  useEffect(() => {
    const onHash = () => setMenuId(parseHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  useEffect(() => {
    api.status().then(setStatus).catch(() => setStatus(null))
  }, [menuId])

  const mocks = status ? Object.entries(status.providers).filter(([, v]) => v === 'mock').map(([k]) => k) : []

  return (
    <div className="app">
      <header className="topbar">
        <a href="#/" className="brand">
          <span className="brand-mark">◐</span> Menu Image Studio
        </a>
        {status && (
          <div className="topbar-meta">
            <span title="GPT images generated today / daily cap">
              AI images today: {status.generated_today}/{status.generation_cap}
            </span>
          </div>
        )}
      </header>
      {mocks.length > 0 && (
        <div className="mock-banner">
          Test mode: <strong>{mocks.join(', ')}</strong> {mocks.length > 1 ? 'are' : 'is'} using mock data
          because no API key is set in <code>backend/.env</code>.
        </div>
      )}
      <main className="content">
        {menuId === null ? <Home maxMb={status?.max_upload_mb ?? 20} /> : <MenuView id={menuId} />}
      </main>
    </div>
  )
}
