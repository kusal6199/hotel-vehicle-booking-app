import React, { useEffect, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { OpenConversation } from './Conversations'
import { PolicyContent, usePolicy } from './Policy'
import { BookingReview } from './Reviews'
import { bookingReturnPath } from './bookingReturn'
import { bookingFilterQuery } from './bookingFilters'
import RoomDates from './RoomDates.jsx'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
function localTime(value) { return new Date(value).toLocaleString(undefined, { timeZone: 'Asia/Kathmandu', dateStyle: 'medium', timeStyle: 'short' }) }
function money(value) { return `NPR ${value}` }

async function request(path, data) {
  let response
  try { response = await fetch(`/api/bookings/${path}`, data !== undefined ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token() }, body: JSON.stringify(data) } : {}) }
  catch (error) { error.outcomeUnknown = data !== undefined; throw error }
  const result = await response.json().catch(() => ({}))
  if (response.status === 401 || (response.status === 403 && result.detail === 'Authentication credentials were not provided.')) throw new Error('Your session has expired. Sign in again to continue.')
  if (!response.ok) { const error = new Error(result.detail || Object.values(result).flat().join(' ') || 'Unable to complete the request.'); error.outcomeUnknown = response.status >= 500 && data !== undefined; throw error }
  return result
}

function submitEsewa(result) {
  if (result.payment_url !== 'https://rc-epay.esewa.com.np/api/epay/main/v2/form') throw new Error('Unexpected payment destination.')
  const form = document.createElement('form')
  form.method = 'POST'; form.action = result.payment_url
  for (const [name, value] of Object.entries(result.fields)) {
    const input = document.createElement('input'); input.type = 'hidden'; input.name = name; input.value = value; form.appendChild(input)
  }
  document.body.appendChild(form); form.submit()
}

function ReservationReceipt({ booking }) {
  return <div className="receipt" role="status"><h3>Reservation created</h3><p>Booking reference: #{booking.id} · {booking.resource_name}</p><p>Hold expires: {localTime(booking.expires_at)} Kathmandu time.</p><p><Link to={`/bookings?reference=${booking.id}`}>Open booking to negotiate and pay</Link></p></div>
}

export function ReservationForm({ user, type, id, capacity }) {
  const { id: listingId } = useParams()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [review, setReview] = useState(null)
  const [booking, setBooking] = useState(null)
  const [checkoutUncertain, setCheckoutUncertain] = useState(false)
  const [checkIn, setCheckIn] = useState('')
  const [checkOut, setCheckOut] = useState('')
  const { policy, error: policyError } = usePolicy()
  if (!user) return <p><Link to="/register" state={{ returnTo: bookingReturnPath(type, listingId, id) }}>Create a customer account to reserve</Link>.</p>
  if (user.role !== 'customer') return <p>Only customer accounts can make reservations.</p>
  async function reviewBooking(event) {
    event.preventDefault(); setBusy(true); setError(''); setReview(null)
    const form = new FormData(event.currentTarget)
    let data
    if (type === 'hotel') data = { room_id: id, check_in: form.get('check_in'), check_out: form.get('check_out'), guests: Number(form.get('guests')) }
    else {
      const start = new Date(form.get('start_at')); const end = new Date(form.get('end_at'))
      if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) { setError('Enter valid dates and times.'); setBusy(false); return }
      data = { vehicle_id: id, start_at: start.toISOString(), end_at: end.toISOString(), road_type: form.get('road_type') }
    }
    try { const quote = await request(`preview/${type}/`, data); setReview({ data, quote }) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function reserve(event) {
    event.preventDefault(); setBusy(true); setError('')
    const form = new FormData(event.currentTarget)
    const data = { ...review.data, quote_token: review.quote.quote_token, terms_accepted: form.get('terms_accepted') === 'on', terms_version: policy.version }
    const negotiate = event.nativeEvent.submitter?.value === 'negotiate'
    let created = false
    try {
      if (negotiate && type === 'vehicle') { setBooking(await request('vehicle/', data)); setReview(null); setBusy(false); return }
      const result = await request(`checkout/${type}/`, data)
      created = true
      submitEsewa(result)
    } catch (err) {
      setCheckoutUncertain(Boolean(created || err.outcomeUnknown))
      setError(err.message)
      setBusy(false)
    }
  }
  if (booking) return <ReservationReceipt booking={booking} />
  return <div className="booking-flow"><form onSubmit={reviewBooking} onChange={() => setReview(null)} className="management-form"><h3><span className="step-number">1</span> Choose your {type === 'hotel' ? 'stay' : 'rental'}</h3>
    {type === 'hotel' ? <><RoomDates roomId={id} checkIn={checkIn} checkOut={checkOut} onChange={(start, end) => { setCheckIn(start); setCheckOut(end); setReview(null) }} /><label>Guests<input name="guests" type="number" min="1" max={capacity} defaultValue="1" required /></label><p>Check-in and check-out are at 14:00 Kathmandu time.</p></> : <><label>Start date and time (your device time)<input name="start_at" type="datetime-local" required /></label><label>End date and time (your device time)<input name="end_at" type="datetime-local" required /></label><label>Road type<select name="road_type"><option value="road">Road</option><option value="off_road">Off-road</option></select></label><p>Each started 24-hour period is charged as one day.</p></>}
    <button disabled={busy || !policy}>{busy ? 'Checking…' : 'Review availability and price'}</button>
  </form>
  {policyError && <p role="alert">{policyError}</p>}{!policy && !policyError && <p role="status">Loading booking terms…</p>}{error && <p role="alert">{error}</p>}
  {review && <form onSubmit={reserve} className="management-form receipt"><h3><span className="step-number">2</span> Review your booking</h3><p>{review.quote.resource_name} · {review.quote.location} · Owner: {review.quote.owner_name}</p><p>{localTime(review.quote.start_at)} to {localTime(review.quote.end_at)} Kathmandu time</p>{review.quote.guests && <p>Guests: {review.quote.guests} · Room capacity: {review.quote.capacity}</p>}{type === 'vehicle' && <p>Road type: {review.quote.road_type.replace('_', '-')} · Seats: {review.quote.capacity}</p>}
    <p>{review.quote.billing_units} {type === 'hotel' ? 'night(s)' : 'started day(s)'} × {money(review.quote.unit_price)} = <strong>{money(review.quote.total_price)}</strong></p><p>Paid cancellations before the start have a 5% fee; the refund is simulated in this test environment.</p><p>eSewa is in test mode. Your booking is confirmed after the test payment is verified.</p>
    <details><summary>Booking rules and cancellation policy</summary><PolicyContent policy={policy} /></details><p><Link to="/terms" target="_blank" rel="noreferrer">Full terms</Link> · <Link to="/cancellation-policy" target="_blank" rel="noreferrer">Cancellation policy</Link></p><label className="checkbox"><input type="checkbox" name="terms_accepted" required /> I have read and agree to the booking terms and cancellation policy.</label><button type="submit" value="pay" disabled={busy || checkoutUncertain}>{busy ? 'Continuing…' : 'Continue to reservation and payment'}</button>{type === 'vehicle' && <button type="submit" value="negotiate" className="secondary-button" disabled={busy || checkoutUncertain}>Reserve to negotiate fare first</button>}{checkoutUncertain && <p role="status">We could not confirm whether your booking was created. <Link to="/bookings">Check your bookings</Link> before trying again.</p>}
  </form>}</div>
}

function CancellationDialog({ preview, busy, onConfirm, onDismiss }) {
  const dialog = useRef(null)
  useEffect(() => { const element = dialog.current; element.showModal(); return () => { if (element.open) element.close() } }, [])
  return <dialog ref={dialog} aria-labelledby="cancel-title" onCancel={event => { event.preventDefault(); if (!busy) onDismiss() }}><p className="eyebrow">REVIEW BEFORE CONFIRMING</p><h2 id="cancel-title">Confirm cancellation</h2><p>Booking reference: #{preview.booking_id} · {preview.resource_name}</p><dl className="cancellation-breakdown"><div><dt>Paid amount</dt><dd>{money(preview.paid_amount)}</dd></div><div><dt>Cancellation fee ({preview.fee_percent}%)</dt><dd>{money(preview.fee)}</dd></div><div><dt>Expected simulated refund</dt><dd>{money(preview.refund)}</dd></div></dl><p>This action is irreversible. {preview.notice}</p><div className="actions"><button type="button" disabled={busy} onClick={onDismiss}>Keep booking</button><button type="button" disabled={busy} className="danger" onClick={onConfirm}>Confirm cancellation</button></div></dialog>
}

function BookingFilters({ params, onApply, onClear }) {
  const [type, setType] = useState(params.get('type') || '')
  function submit(event) {
    event.preventDefault()
    onApply(bookingFilterQuery(new FormData(event.currentTarget).entries()))
  }
  return <form className="booking-filters" onSubmit={submit}><h2>Find bookings</h2>
    <label>Listing, room or booking reference<input name="search" maxLength="100" defaultValue={params.get('search') || ''} placeholder="Name or reference" /></label>
    <label>Booking type<select name="type" value={type} onChange={event => setType(event.target.value)}><option value="">All types</option><option value="hotel">Hotel</option><option value="vehicle">Vehicle</option></select></label>
    <label>Status<select name="status" defaultValue={params.get('status') || ''}><option value="">All statuses</option><option value="RESERVED">Reserved</option><option value="CONFIRMED">Confirmed</option><option value="CANCELLED">Cancelled</option><option value="COMPLETED">Completed</option><option value="EXPIRED">Expired</option></select></label>
    <label>Booking dates<select name="period" defaultValue={params.get('period') || ''}><option value="">Any time</option><option value="upcoming">Upcoming</option><option value="current">Ongoing dates</option><option value="past">Past</option></select></label>
    <label>Start date from<input type="date" name="date_from" defaultValue={params.get('date_from') || ''} /></label><label>Start date to<input type="date" name="date_to" defaultValue={params.get('date_to') || ''} /></label><label>End date from<input type="date" name="end_from" defaultValue={params.get('end_from') || ''} /></label><label>End date to<input type="date" name="end_to" defaultValue={params.get('end_to') || ''} /></label>
    {type === 'vehicle' && <label>Road type<select name="road_type" defaultValue={params.get('road_type') || ''}><option value="">Any road</option><option value="road">Road</option><option value="off_road">Off-road</option></select></label>}
    <label>Sort by reservation date<select name="ordering" defaultValue={params.get('ordering') || 'newest'}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label>
    <div className="actions"><button type="submit">Apply filters</button><button type="button" className="filter-clear" onClick={event => { event.currentTarget.form.reset(); setType(''); onClear() }}>Clear filters</button></div><p className="filter-help">Dates use Kathmandu time. Time periods include all statuses.</p>
  </form>
}

export function BookingList({ user }) {
  const [params, setParams] = useSearchParams()
  const page = Number(params.get('page') || 1)
  const query = params.toString()
  const [version, setVersion] = useState(0)
  const [state, setState] = useState({ query: null, data: null, error: '' })
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [cancelPreview, setCancelPreview] = useState(null)
  useEffect(() => {
    let active = true
    request(query ? `?${query}` : '').then(data => { if (active) setState({ query, data, error: '' }) }).catch(error => { if (active) setState({ query, data: null, error: error.message }) })
    return () => { active = false }
  }, [query, version])
  function setPage(nextPage) { const next = new URLSearchParams(params); next.set('page', String(nextPage)); setParams(next) }
  async function startEsewa(booking) {
    setBusy(true); setActionError(''); setNotice('')
    try {
      const result = await request(`${booking.id}/esewa/start/`, {})
      submitEsewa(result)
    } catch (err) { setActionError(err.message); setVersion(v => v + 1); setBusy(false) }
  }
  async function startCancel(booking) {
    setBusy(true); setActionError(''); setNotice('')
    try { setCancelPreview(await request(`${booking.id}/cancellation-preview/`)) } catch (err) { setActionError(err.message); setVersion(v => v + 1) } finally { setBusy(false) }
  }
  async function act(id, action) {
    setBusy(true); setActionError(''); setNotice('')
    try { const result = await request(`${id}/${action === 'complete' ? 'complete' : 'cancel'}/`, {}); setCancelPreview(null); setNotice(action === 'complete' ? 'Booking marked completed.' : result.payment?.refund ? 'Booking cancelled. See the simulated refund below.' : 'Unpaid reservation cancelled. No payment or refund was recorded.'); setVersion(v => v + 1) }
    catch (err) { setCancelPreview(null); setActionError(err.message); setVersion(v => v + 1) } finally { setBusy(false) }
  }
  return <section className="booking-history"><p className="eyebrow">YOUR RESERVATIONS</p><h1>Bookings and receipts</h1><p>Times are shown in Kathmandu time. Payments and refunds are simulations; no money or card details are collected. Paid bookings cancelled before the start incur a 5% fee; unpaid cancellations have no payment fee.</p><BookingFilters key={query} params={params} onApply={setParams} onClear={() => setParams({})} />{params.get('reference') && <p role="status">Showing booking #{params.get('reference')}. Use Clear filters to return to all bookings.</p>}<button onClick={() => setVersion(v => v + 1)}>Refresh status</button>{actionError && <p role="alert">{actionError}</p>}{notice && <p role="status">{notice}</p>}
    {state.query !== query ? <p role="status">Loading bookings…</p> : state.error ? <p role="alert">{state.error}</p> : <><p role="status">{state.data.count} {state.data.count === 1 ? 'booking' : 'bookings'} found.</p>{state.data.results.length ? state.data.results.map(booking => <article key={booking.id} className="room-card receipt"><h2>{booking.resource_name}</h2><p><Link to={`/bookings?reference=${booking.id}`}>View booking details</Link></p><p>Booking reference: #{booking.id} · {booking.room ? 'Hotel' : 'Vehicle'} · Customer: {booking.customer_name} · Owner: {booking.owner_name}</p><p><span className={`status-badge status-${booking.status.toLowerCase()}`}>{booking.status}</span></p><p>{localTime(booking.start_at)} to {localTime(booking.end_at)}</p>{booking.guests && <p>Guests: {booking.guests}</p>}<p>{booking.billing_units} {booking.room ? 'night(s)' : 'started day(s)'} × {money(booking.unit_price)} · {booking.negotiated ? 'Agreed total' : 'Total'}: {money(booking.total_price)}{booking.road_type && ` · ${booking.road_type.replace('_', '-')} rate`}</p>{booking.negotiated && <p>The agreed total may differ from the original listed rate.</p>}{booking.terms_version ? <p>Terms accepted: {booking.terms_version} on {localTime(booking.terms_accepted_at)}</p> : <p>Historical booking: no terms acceptance record.</p>}{booking.status === 'RESERVED' && <p>Hold expires: {localTime(booking.expires_at)}</p>}{booking.estimated_cancellation && <p>If paid and cancelled before start: 5% fee {money(booking.estimated_cancellation.fee)}; simulated refund {money(booking.estimated_cancellation.refund)}. Unpaid cancellations have no payment fee.</p>}{!booking.payment && <p>Payment: Not paid</p>}{booking.payment && <p>{booking.payment.method === 'esewa_uat' ? 'eSewa UAT payment' : 'Demo payment'}: {money(booking.payment.amount)}{booking.payment.refund && ` · Simulated refund: ${money(booking.payment.refund.amount)} · Fee: ${money(booking.payment.refund.fee)}`}</p>}{(booking.cancelled_at || booking.payment?.refund?.created_at) && <p>Cancelled: {localTime(booking.cancelled_at || booking.payment.refund.created_at)}</p>}{user.role === 'customer' && booking.esewa_attempt && booking.esewa_attempt.status !== 'paid' && <p>eSewa UAT: {booking.esewa_attempt.status.replace('_', ' ')}. <Link to={`/esewa/return/${booking.esewa_attempt.transaction_uuid}`}>Check payment status</Link>{booking.esewa_attempt.status !== 'failed' && ' · Do not pay again until the status is clear.'}</p>}{user.role === 'customer' && ['RESERVED', 'CONFIRMED'].includes(booking.status) && <div className="actions">{booking.status === 'RESERVED' && !booking.esewa_attempt && <button disabled={busy} onClick={() => startEsewa(booking)}>Continue to eSewa test payment</button>}<button disabled={busy || (booking.esewa_attempt && !['paid', 'failed'].includes(booking.esewa_attempt.status))} className="danger" onClick={() => startCancel(booking)}>Cancel booking</button></div>}{user.role === 'super_admin' && booking.status === 'CONFIRMED' && booking.payment && !booking.payment.refund && new Date(booking.end_at) <= new Date() && <button disabled={busy} onClick={() => act(booking.id, 'complete')}>Mark completed</button>}{user.role === 'customer' && booking.review_eligible && <BookingReview bookingId={booking.id} room={!!booking.room} />}{booking.vehicle && ['customer', 'vehicle_owner'].includes(user.role) && <OpenConversation bookingId={booking.id} />}</article>) : <p className="empty-state">No bookings match these filters.</p>}
      <div className="actions">{state.data.previous && <button onClick={() => setPage(page - 1)}>Previous page</button>}{state.data.next && <button onClick={() => setPage(page + 1)}>Next page</button>}</div></>}
    {cancelPreview && <CancellationDialog preview={cancelPreview} busy={busy} onConfirm={() => act(cancelPreview.booking_id, 'cancel')} onDismiss={() => setCancelPreview(null)} />}
  </section>
}
