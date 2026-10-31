import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
async function api(path, body) {
  const response = await fetch(path, body !== undefined ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token() }, body: JSON.stringify(body) } : {})
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.detail || Object.values(result).flat().join(' ') || 'Unable to complete the request.')
  return result
}

export function OpenConversation({ bookingId }) {
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function open() {
    setBusy(true); setError('')
    try { const conversation = await api('/api/conversations/', { booking_id: bookingId }); navigate(`/conversations/${conversation.id}`) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <div><button disabled={busy} onClick={open}>{busy ? 'Opening…' : 'Messages and fare offers'}</button>{error && <p role="alert">{error}</p>}</div>
}

export function ConversationList() {
  const [page, setPage] = useState(1)
  const [state, setState] = useState({ page: 0, data: null, error: '' })
  useEffect(() => {
    let active = true
    api(`/api/conversations/?page=${page}`).then(data => { if (active) setState({ page, data, error: '' }) }).catch(error => { if (active) setState({ page, data: null, error: error.message }) })
    return () => { active = false }
  }, [page])
  return <section><h1>Messages and fare offers</h1><p>Open a conversation from a vehicle booking to discuss its fare.</p>
    {state.page !== page ? <p role="status">Loading conversations…</p> : state.error ? <p role="alert">{state.error}</p> : <>{state.data.results.length ? state.data.results.map(c => <article className="room-card" key={c.id}><h2><Link to={`/conversations/${c.id}`}>{c.vehicle_name}</Link></h2><p>Customer: {c.customer_name} · Owner: {c.owner_name}</p>{!c.current_owner && <p>This conversation is closed because the vehicle owner changed.</p>}</article>) : <p>No conversations yet.</p>}
      <div className="actions">{state.data.previous && <button onClick={() => setPage(p => p - 1)}>Previous page</button>}{state.data.next && <button onClick={() => setPage(p => p + 1)}>Next page</button>}</div></>}
  </section>
}

export function Conversation({ user }) {
  const { id } = useParams()
  const [state, setState] = useState({ id: '', data: null, error: '' })
  const [refresh, setRefresh] = useState(0)
  const [messagePage, setMessagePage] = useState(1)
  const [offerPage, setOfferPage] = useState(1)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const base = `/api/conversations/${id}/`
  useEffect(() => {
    let active = true
    async function load() {
      try {
        const [conversation, messages, offers] = await Promise.all([api(base), api(`${base}messages/?page=${messagePage}`), api(`${base}offers/?page=${offerPage}`)])
        const booking = await api(`/api/bookings/${conversation.booking}/`)
        if (active) setState({ id, data: { conversation, messages, offers, booking }, error: '' })
      } catch (err) { if (active) setState({ id, data: null, error: err.message }) }
    }
    load()
    const interval = setInterval(load, 15000)
    return () => { active = false; clearInterval(interval) }
  }, [base, id, refresh, messagePage, offerPage])
  async function submit(event, endpoint) {
    event.preventDefault(); setBusy(true); setError('')
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form).entries())
    try { await api(`${base}${endpoint}/`, data); form.reset(); if (endpoint === 'messages') setMessagePage(1); else setOfferPage(1); setRefresh(n => n + 1) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function respond(offer, action) {
    setBusy(true); setError('')
    try { await api(`${base}offers/${offer.id}/${action}/`, {}); setRefresh(n => n + 1) }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const result = state.id === id ? state : { data: null, error: '' }
  const canOffer = result.data && result.data.conversation.current_owner && result.data.booking.status === 'RESERVED' && !result.data.offers.results.some(offer => offer.status === 'ACCEPTED')
  return <section><p><Link to="/conversations">All conversations</Link> · <Link to="/bookings">Bookings</Link></p><h1>Conversation</h1>
    {!result.data ? result.error ? <p role="alert">{result.error}</p> : <p role="status">Loading conversation…</p> : <>
      <p>{result.data.conversation.vehicle_name} · Customer: {result.data.conversation.customer_name} · Owner: {result.data.conversation.owner_name}</p>
      <p>Booking status: {result.data.booking.status} · Current total: {result.data.booking.total_price}</p>
      {!result.data.conversation.current_owner && <p role="status">This conversation is closed because the vehicle owner changed. Start a new conversation from the booking.</p>}
      <p>Offers are for the total booking price and can be accepted only by the other participant while the unpaid hold is active. Messages refresh every 15 seconds.</p>
      {error && <p role="alert">{error}</p>}
      <h2>Fare offers</h2>
      {result.data.offers.results.length ? result.data.offers.results.map(offer => <article className="room-card" key={offer.id}><p>{offer.sender_name}: {offer.amount} · {offer.status}</p>{offer.status === 'PENDING' && offer.sender_name !== user.username && canOffer && <div className="actions"><button disabled={busy} onClick={() => respond(offer, 'accept')}>Accept offer</button><button disabled={busy} onClick={() => respond(offer, 'reject')}>Reject offer</button></div>}</article>) : <p>No fare offers yet.</p>}
      <div className="actions">{result.data.offers.previous && <button onClick={() => setOfferPage(p => p - 1)}>Newer offers</button>}{result.data.offers.next && <button onClick={() => setOfferPage(p => p + 1)}>Older offers</button>}</div>
      {canOffer && <form className="management-form" onSubmit={event => submit(event, 'offers')}><label>Offer or counteroffer: total price<input name="amount" type="number" min="0.01" max="999999999999.99" step="0.01" required /></label><button disabled={busy}>Send offer</button></form>}
      <h2>Messages</h2>{result.data.messages.results.length ? result.data.messages.results.map(message => <article className="room-card" key={message.id}><strong>{message.sender_name}</strong><p>{message.text}</p><small>{new Date(message.created_at).toLocaleString()}</small></article>) : <p>No messages yet.</p>}
      <div className="actions">{result.data.messages.previous && <button onClick={() => setMessagePage(p => p - 1)}>Newer messages</button>}{result.data.messages.next && <button onClick={() => setMessagePage(p => p + 1)}>Older messages</button>}</div>
      {result.data.conversation.current_owner && <form className="management-form" onSubmit={event => submit(event, 'messages')}><label>Message<textarea name="text" maxLength="2000" required /></label><button disabled={busy}>Send message</button></form>}
    </>}
  </section>
}
