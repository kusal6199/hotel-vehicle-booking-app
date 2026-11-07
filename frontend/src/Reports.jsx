import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

export default function Reports() {
  const [query, setQuery] = useState('')
  const [state, setState] = useState({ query: null, data: null, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    fetch(`/api/bookings/report/${query ? `?${query}` : ''}`, { signal: controller.signal }).then(async response => {
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(data.detail || Object.values(data).flat().join(' ') || 'Unable to load the report.')
      return data
    }).then(data => setState({ query, data, error: '' })).catch(error => {
      if (error.name !== 'AbortError') setState({ query, data: null, error: error.message })
    })
    return () => controller.abort()
  }, [query])
  function apply(event) {
    event.preventDefault()
    const params = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget).entries()) if (value) params.set(key, value)
    setQuery(params.toString())
  }
  const isLoading = state.query !== query
  const counts = [['total', 'Total bookings'], ['hotels', 'Hotel bookings'], ['vehicles', 'Vehicle bookings'], ['upcoming', 'Upcoming'], ['reserved', 'Reserved'], ['confirmed', 'Confirmed'], ['completed', 'Completed'], ['cancelled', 'Cancelled'], ['expired', 'Expired']]
  const money = [['gross_payments', 'Gross demo payments'], ['cancellation_fees', 'Recorded cancellation fees'], ['refunds', 'Simulated refunds'], ['net_collections', 'Net simulated collections']]
  return <section className="reports"><p className="eyebrow">DEMO REPORTING</p><h1>Booking and payment report</h1><p>Amounts are simulated; no real money is collected. Vendors see bookings for their currently assigned listings.</p>
    <form className="report-filters" onSubmit={apply}><label>Booking start from<input type="date" name="date_from" /></label><label>Booking start to<input type="date" name="date_to" /></label><button>Show report</button><button type="button" className="filter-clear" onClick={event => { event.currentTarget.form.reset(); setQuery('') }}>Clear dates</button></form>
    <p className="report-note">Dates use Kathmandu time and select bookings by their start date. Payment and refund totals include the records for those bookings, regardless of transaction date.</p>
    {isLoading ? <p role="status">Loading report…</p> : state.error ? <p role="alert">{state.error}</p> : <><h2>Booking summary</h2><div className="booking-summary-grid">{counts.map(([key, label]) => <div className="booking-summary-item" key={key}><span>{label}</span><strong>{state.data.bookings[key]}</strong></div>)}</div><h2>Simulated payments and refunds</h2><p>{state.data.demo.payment_count} demo payments · {state.data.demo.refund_count} simulated refunds</p><dl className="report-totals">{money.map(([key, label]) => <div key={key}><dt>{label}</dt><dd>NPR {state.data.demo[key]}</dd></div>)}</dl><p className="report-note">Net simulated collections equal gross demo payments minus simulated refunds. Recorded cancellation fees are included in net collections.</p></>}
    <Link to="/bookings">View booking history</Link>
  </section>
}
