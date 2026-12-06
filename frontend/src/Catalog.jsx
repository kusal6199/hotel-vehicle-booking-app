import React, { useEffect, useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { ReservationForm } from './Bookings'
import { CatalogCard, ListingImage } from './CatalogCards'
import { ListingReviews, RatingSummary, RoomReviews } from './Reviews'
import { bookingReturnPath } from './bookingReturn'

function useCatalog(url) {
  const [state, setState] = useState({ url: '', loading: true, data: null, error: '' })
  useEffect(() => {
    const controller = new AbortController()
    fetch(url, { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error(response.status === 404 ? 'Listing not found.' : 'Unable to load listings. Please try again.')
      return response.json()
    }).then(data => setState({ url, loading: false, data, error: '' })).catch(error => {
      if (error.name !== 'AbortError') setState({ url, loading: false, data: null, error: error.message })
    })
    return () => controller.abort()
  }, [url])
  return state.url === url ? state : { loading: true, data: null, error: '' }
}

function FilterForm({ type, params, setParams }) {
  const hotels = type === 'hotels'
  function submit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const next = new URLSearchParams()
    for (const [key, value] of form.entries()) if (value.trim()) next.set(key, value.trim())
    setParams(next)
  }
  return <form className="catalog-filters" onSubmit={submit}>
    <label>Location<input name="location" defaultValue={params.get('location') || ''} maxLength="200" /></label>
    <label>{hotels ? 'Minimum guests per room' : 'Minimum seats'}<input name={hotels ? 'guests' : 'seats'} type="number" min="1" max="32767" defaultValue={params.get(hotels ? 'guests' : 'seats') || ''} /></label>
    <label>{hotels ? 'Maximum room price per night' : 'Maximum road price per day'}<input name="max_price" type="number" min="0.01" max="99999999.99" step="0.01" defaultValue={params.get('max_price') || ''} /></label>
    {!hotels && <label>Condition<select name="condition" defaultValue={params.get('condition') || ''}><option value="">Any condition</option><option value="new">New</option><option value="excellent">Excellent</option><option value="good">Good</option><option value="fair">Fair</option></select></label>}
    <button>Search</button>
  </form>
}

export function CatalogList({ type }) {
  const [params, setParams] = useSearchParams()
  const query = params.toString()
  const state = useCatalog(`/api/browse/${type}/${query ? `?${query}` : ''}`)
  const hotels = type === 'hotels'
  const page = Number(params.get('page') || 1)
  function goPage(value) { const next = new URLSearchParams(params); next.set('page', value); setParams(next) }
  return <div className="catalog-page"><section className={`catalog-hero ${hotels ? 'hotel-hero' : 'vehicle-hero'}`}><p className="hero-kicker">{hotels ? 'FIND YOUR PLACE' : 'FIND YOUR WAY'}</p><h1>{hotels ? 'A stay worth looking forward to.' : 'Your next journey starts here.'}</h1><p>{hotels ? 'Explore rooms and welcoming stays for your next trip.' : 'Explore vehicles for the road and the road less travelled.'}</p></section><section className="catalog-content"><h2>Find {type}</h2><p>Search by location, capacity and price. Listing availability is set by the owner; check your dates on the detail page.</p>
    <FilterForm key={`${type}-${query}`} type={type} params={params} setParams={setParams} />
    {state.loading ? <p role="status">Loading listings…</p> : state.error ? <p role="alert">{state.error}</p> : <><p role="status">{state.data.count} {state.data.count === 1 ? 'listing' : 'listings'} found.</p>
      {state.data.results.length === 0 ? <p className="empty-state">No matching listings. Try different filters.</p> : <div className="card-grid">{state.data.results.map(item => <CatalogCard key={item.id} item={item} type={type} />)}</div>}
      <div className="actions">{state.data.previous && <button onClick={() => goPage(page - 1)}>Previous page</button>}{state.data.next && <button onClick={() => goPage(page + 1)}>Next page</button>}</div>
    </>}
  </section></div>
}

export function CatalogDetail({ type, user }) {
  const { id } = useParams()
  const location = useLocation()
  const state = useCatalog(`/api/browse/${type}/${id}/`)
  const hotels = type === 'hotels'
  useEffect(() => { if (!state.loading && location.state?.bookingReturn && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView() }, [state.loading, location.hash, location.state])
  return <section className="detail-page"><p><Link to={`/${type}`}>← Back to {type}</Link></p>{state.loading ? <p role="status">Loading details…</p> : state.error ? <p role="alert">{state.error}</p> : <>
    <p className="eyebrow">{hotels ? 'YOUR STAY' : 'YOUR JOURNEY'} · {state.data.location}</p><h1>{state.data.name}</h1>{location.state?.bookingReturn && <p className="booking-auth-notice" role="status">You’re back at your selected listing. Please review your dates and booking details before reserving.</p>}<RatingSummary average={state.data.average_rating} count={state.data.review_count} /><ListingImage item={state.data} className="detail-photo" />{state.data.name.endsWith('(Demo)') && <p>Demo listing · Images are illustrative.</p>}{state.data.description && <p className="detail-description">{state.data.description}</p>}
    {hotels ? <><div className="section-heading"><div><h2>Choose your room</h2><p>Rooms are listed by the owner. Check availability for your dates below.</p></div></div>{state.data.rooms.length ? state.data.rooms.map(room => <article className="room-card detail-room" key={room.id}><ListingImage item={room} /><div><p className="eyebrow">ROOM · UP TO {room.capacity} GUESTS</p><h3>{room.name}</h3>{room.description && <p>{room.description}</p>}<p><strong>NPR {room.price_per_night}</strong> / night</p><RoomReviews room={room} />{user ? <a href={`#reserve-room-${room.id}`}>Book this room ↓</a> : <Link to="/register" state={{ returnTo: bookingReturnPath('hotel', id, room.id) }}>Book this room ↓</Link>}<div id={`reserve-room-${room.id}`}><ReservationForm user={user} type="hotel" id={room.id} capacity={room.capacity} /></div></div></article>) : <p className="empty-state">No rooms currently listed as available.</p>}</> : <><div className="vehicle-facts"><p>Owner <strong>{state.data.owner_name}</strong></p><p>Condition <strong>{state.data.condition}</strong></p><p>Seats <strong>{state.data.seating_capacity}</strong></p><p>Road <strong>NPR {state.data.road_price_per_day} / day</strong></p><p>Off-road <strong>NPR {state.data.off_road_price_per_day} / day</strong></p></div><p>Availability is set by the owner; the reservation checks the requested dates.</p>{user ? <a className="button-link" href="#vehicle-reservation">Book this vehicle</a> : <Link className="button-link" to="/register" state={{ returnTo: bookingReturnPath('vehicle', id) }}>Book this vehicle</Link>}<p>After reserving, customers can open a conversation with the owner to negotiate an eligible unpaid fare.</p><div id="vehicle-reservation"><ReservationForm user={user} type="vehicle" id={state.data.id} /></div></>}
    <ListingReviews key={`${type}-${id}`} type={type} id={id} /><p className="policy-links"><Link to="/terms">Booking terms</Link> · <Link to="/cancellation-policy">Cancellation policy</Link></p>
  </>}</section>
}
