import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

function dateTime(value) {
  return new Date(value).toLocaleString(undefined, { timeZone: 'Asia/Kathmandu', dateStyle: 'medium', timeStyle: 'short' })
}

export default function BookingDashboard({ admin = false }) {
  const [state, setState] = useState({ data: null, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/bookings/dashboard/', { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error('Unable to load booking summary. Please refresh to try again.')
      return response.json()
    }).then(data => setState({ data, error: '' })).catch(error => {
      if (error.name !== 'AbortError') setState({ data: null, error: error.message })
    })
    return () => controller.abort()
  }, [])
  if (state.error) return <p role="alert">{state.error}</p>
  if (!state.data) return <p role="status">Loading booking summary…</p>
  const { summary, recent } = state.data
  const counts = [['upcoming', 'Upcoming'], ['reserved', 'Unpaid holds'], ['confirmed', 'Confirmed'], ['completed', 'Completed'], ['cancelled', 'Cancelled'], ['expired', 'Expired']]
  return <div className="dashboard-bookings"><div className="dashboard-heading"><div><h2>Booking overview</h2><p>{summary.total} total · {summary.hotels} hotel · {summary.vehicles} vehicle</p></div><Link to={admin ? '/admin-dashboard/reservations' : '/bookings'}>View all bookings →</Link></div>
    <div className="booking-summary-grid">{counts.map(([key, label]) => <div key={key} className="booking-summary-item"><span>{label}</span><strong>{summary[key]}</strong></div>)}</div>
    <h3>Recent bookings</h3>{recent.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Listing</th><th scope="col">Customer</th><th scope="col">Start · Kathmandu</th><th scope="col">Status</th><th scope="col">Payment</th></tr></thead><tbody>{recent.map(booking => <tr key={booking.id}><td><Link to={`/bookings?reference=${booking.id}`}><strong>{booking.resource_name}</strong></Link><br /><small>{booking.room ? 'Hotel' : 'Vehicle'} · #{booking.id}</small></td><td>{booking.customer_name}</td><td>{dateTime(booking.start_at)}</td><td><span className={`status-badge status-${booking.status.toLowerCase()}`}>{booking.status}</span></td><td>{booking.payment?.refund ? 'DEMO REFUNDED' : booking.payment ? 'DEMO PAID' : 'Not paid'}</td></tr>)}</tbody></table></div> : <p className="empty-state">No bookings to show yet.</p>}
    <p className="dashboard-note">Availability and booking details are checked by the server. Payments are simulated.</p>
  </div>
}
