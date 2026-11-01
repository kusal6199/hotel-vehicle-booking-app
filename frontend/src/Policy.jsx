import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

export function usePolicy() {
  const [state, setState] = useState({ policy: null, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/bookings/policy/', { signal: controller.signal }).then(response => {
      if (!response.ok) throw new Error('Unable to load booking terms. Please reload the page.')
      return response.json()
    }).then(policy => setState({ policy, error: '' })).catch(error => {
      if (error.name !== 'AbortError') setState({ policy: null, error: error.message })
    })
    return () => controller.abort()
  }, [])
  return state
}

export function PolicyContent({ policy }) {
  return <>{policy.terms.map(term => <div key={term.title}><h3>{term.title}</h3><p>{term.text}</p></div>)}<p>Policy version: {policy.version}. The configured hold is up to {policy.hold_minutes} minutes, ending no later than the booking start.</p></>
}

export function PolicyPage({ cancellation = false }) {
  const { policy, error } = usePolicy()
  return <section><h1>{cancellation ? 'Cancellation policy' : 'Booking terms and conditions'}</h1>{error ? <p role="alert">{error}</p> : !policy ? <p role="status">Loading policy…</p> : cancellation ? <><p>{policy.terms.find(item => item.title === 'Cancellation and refunds')?.text}</p><p>Cancellation fees are rounded to two decimal places; refunds are simulated and equal the recorded payment minus the rounded fee. Existing completed refunds are not recalculated.</p><p>Policy version: {policy.version}</p><Link to="/terms">Read all booking terms</Link></> : <><PolicyContent policy={policy} /><Link to="/cancellation-policy">View cancellation policy</Link></>}</section>
}
