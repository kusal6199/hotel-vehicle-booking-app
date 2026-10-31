import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

function App() {
  const [status, setStatus] = useState('Checking backend…')
  useEffect(() => {
    fetch('/api/health/').then(response => { if (!response.ok) throw new Error('Backend unavailable'); return response.json() }).then(() => setStatus('Backend connected')).catch(() => setStatus('Backend unavailable'))
  }, [])
  return <main><h1>Hotel and Vehicle Booking</h1><p>Academic project setup</p><p role="status">{status}</p></main>
}
createRoot(document.getElementById('root')).render(<App />)
