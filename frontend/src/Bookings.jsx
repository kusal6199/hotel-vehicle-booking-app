import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { OpenConversation } from './Conversations'
import { PolicyContent, usePolicy } from './Policy'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
function localTime(value) { return new Date(value).toLocaleString(undefined, { timeZone: 'Asia/Kathmandu', dateStyle: 'medium', timeStyle: 'short' }) }

async function request(path, data) {
  const response = await fetch(`/api/bookings/${path}`, data ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token() }, body: JSON.stringify(data) } : {})
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.detail || Object.values(result).flat().join(' ') || 'Unable to complete the request.')
  return result
}

export function ReservationForm({ user, type, id }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [booking, setBooking] = useState(null)
  const { policy, error: policyError } = usePolicy()
  if (!user) return <p><Link to="/login">Sign in</Link> as a customer to reserve.</p>
  if (user.role !== 'customer') return <p>Only customer accounts can make reservations.</p>
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setBooking(null)
    const form = new FormData(event.currentTarget)
    let data
    if (type === 'hotel') data = { room_id: id, check_in: form.get('check_in'), check_out: form.get('check_out') }
    else {
      const start = new Date(form.get('start_at')); const end = new Date(form.get('end_at'))
      if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) { setError('Enter valid dates and times.'); setBusy(false); return }
      data = { vehicle_id: id, start_at: start.toISOString(), end_at: end.toISOString(), road_type: form.get('road_type') }
    }
    data.terms_accepted = form.get("terms_accepted") === "on"
    data.terms_version = policy?.version
    try { setBooking(await request(`${type}/`, data)) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form onSubmit={submit} className="management-form"><h3>{type === 'hotel' ? 'Reserve this room' : 'Reserve this vehicle'}</h3>
    {type === 'hotel' ? <><label>Check-in date<input name="check_in" type="date" required /></label><label>Check-out date<input name="check_out" type="date" required /></label><p>Check-in and check-out are at 14:00 Kathmandu time.</p></> : <><label>Start date and time (your device time)<input name="start_at" type="datetime-local" required /></label><label>End date and time (your device time)<input name="end_at" type="datetime-local" required /></label><label>Road type<select name="road_type"><option value="road">Road</option><option value="off_road">Off-road</option></select></label><p>Each started 24-hour period is charged as one day.</p></>}
    <h3>Booking rules and cancellation policy</h3><p>Unpaid reservations are held temporarily, no later than the start time. Confirm using a simulated payment from your bookings. Before the start, cancelling a paid booking incurs a 5% fee and a simulated refund of the remainder; an unpaid cancellation has no payment fee.</p>
    {policyError ? <p role="alert">{policyError}</p> : !policy ? <p role="status">Loading booking terms…</p> : <><details><summary>Read the booking terms and conditions</summary><PolicyContent policy={policy} /></details><p><Link to="/terms" target="_blank" rel="noreferrer">Full terms</Link> · <Link to="/cancellation-policy" target="_blank" rel="noreferrer">Cancellation policy</Link></p><label className="checkbox"><input type="checkbox" name="terms_accepted" required /> I have read and agree to the booking terms and cancellation policy.</label></>}
    {error && <p role="alert">{error}</p>}{booking && <p role="status">Reserved. Total: {booking.total_price}. Hold expires {localTime(booking.expires_at)} Kathmandu time. <Link to="/bookings">View bookings</Link></p>}
    <button disabled={busy || !policy}>{busy ? 'Reserving…' : 'Reserve'}</button>
  </form>
}

export function BookingList({ user }) {
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [state, setState] = useState({ page: 0, data: null, error: '' })
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let active = true
    request(`?page=${page}`).then(data => { if (active) setState({ page, data, error: '' }) }).catch(error => { if (active) setState({ page, data: null, error: error.message }) })
    return () => { active = false }
  }, [page, version])
  async function act(booking, action) {
    if (action === 'cancel' && !window.confirm('Cancel this booking? Paid bookings incur a 5% simulated cancellation fee before the start.')) return
    setBusy(true); setActionError(''); setNotice('')
    try { const result = await request(`${booking.id}/${action === 'pay' ? 'demo-payment' : 'cancel'}/`, {}); setNotice(action === 'pay' ? 'Demo payment recorded; booking confirmed.' : result.payment?.refund ? 'Booking cancelled. See the simulated refund below.' : 'Unpaid reservation cancelled. No payment or refund was recorded.'); setVersion(v => v + 1) }
    catch (err) { setActionError(err.message) } finally { setBusy(false) }
  }
  return <section><h1>Bookings</h1><p>Times are shown in Kathmandu time. Payments and refunds are simulations; no money or card details are collected. Before the start, cancelling any paid booking incurs a 5% fee; the remainder is refunded in the simulation. Unpaid cancellations have no payment fee.</p><button onClick={() => setVersion(v => v + 1)}>Refresh status</button>{actionError && <p role="alert">{actionError}</p>}{notice && <p role="status">{notice}</p>}
    {state.page !== page ? <p role="status">Loading bookings…</p> : state.error ? <p role="alert">{state.error}</p> : <>{state.data.results.length ? state.data.results.map(booking => <article key={booking.id} className="room-card"><h2>{booking.resource_name}</h2><p>Customer: {booking.customer_name} · Status: {booking.status}</p><p>{localTime(booking.start_at)} to {localTime(booking.end_at)}</p><p>Total: {booking.total_price}{booking.road_type && ` · ${booking.road_type.replace('_', '-')} rate`}</p>{booking.status === 'RESERVED' && <p>Hold expires: {localTime(booking.expires_at)}</p>}{booking.payment && <p>Demo payment: {booking.payment.amount}{booking.payment.refund && ` · Simulated refund: ${booking.payment.refund.amount} · Fee: ${booking.payment.refund.fee}`}</p>}{user.role === 'customer' && ['RESERVED', 'CONFIRMED'].includes(booking.status) && <div className="actions">{booking.status === 'RESERVED' && <button disabled={busy} onClick={() => act(booking, 'pay')}>Confirm with demo payment</button>}<button disabled={busy} className="danger" onClick={() => act(booking, 'cancel')}>Cancel booking</button></div>}{booking.vehicle && ['customer', 'vehicle_owner'].includes(user.role) && <OpenConversation bookingId={booking.id} />}</article>) : <p>No bookings yet.</p>}
      <div className="actions">{state.data.previous && <button onClick={() => setPage(p => p - 1)}>Previous page</button>}{state.data.next && <button onClick={() => setPage(p => p + 1)}>Next page</button>}</div></>}
  </section>
}
