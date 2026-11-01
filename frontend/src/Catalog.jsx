import React, { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ReservationForm } from './Bookings'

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

function ListingImage({ item }) {
  return item.image_url ? <img className="listing-image" src={item.image_url} alt={item.name} /> : null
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
  return <section><h1>{hotels ? 'Browse hotels' : 'Browse vehicles'}</h1><p>Search by location, capacity and price. Availability is set by the owner and does not reflect specific dates yet.</p>
    <FilterForm key={`${type}-${query}`} type={type} params={params} setParams={setParams} />
    {state.loading ? <p role="status">Loading listings…</p> : state.error ? <p role="alert">{state.error}</p> : <><p role="status">{state.data.count} {state.data.count === 1 ? 'listing' : 'listings'} found.</p>
      {state.data.results.length === 0 ? <p>No matching listings. Try different filters.</p> : state.data.results.map(item => <article className="room-card" key={item.id}>
        <h2><Link to={`/${type}/${item.id}`}>{item.name}</Link></h2><p>{item.location}</p><ListingImage item={item} />
        {hotels ? <p>{item.min_price === null ? 'No rooms currently listed as available.' : `Lowest available room: ${item.min_price} per night (any capacity).`}</p> : <p>{item.seating_capacity} seats · {item.condition} · Road: {item.road_price_per_day} per day · Off-road: {item.off_road_price_per_day} per day</p>}
        <Link to={`/${type}/${item.id}`}>View details<span className="visually-hidden"> for {item.name}</span></Link>
      </article>)}
      <div className="actions">{state.data.previous && <button onClick={() => goPage(page - 1)}>Previous page</button>}{state.data.next && <button onClick={() => goPage(page + 1)}>Next page</button>}</div>
    </>}
  </section>
}

export function CatalogDetail({ type, user }) {
  const { id } = useParams()
  const state = useCatalog(`/api/browse/${type}/${id}/`)
  const hotels = type === 'hotels'
  return <section><p><Link to={`/${type}`}>Back to {type}</Link></p>{state.loading ? <p role="status">Loading details…</p> : state.error ? <p role="alert">{state.error}</p> : <>
    <h1>{state.data.name}</h1><p>{state.data.location}</p><ListingImage item={state.data} />{state.data.description && <p>{state.data.description}</p>}
    {hotels ? <><h2>Rooms</h2><p>Availability is set by the owner and does not reflect specific dates.</p>{state.data.rooms.length ? state.data.rooms.map(room => <article className="room-card" key={room.id}><h3>{room.name}</h3><ListingImage item={room} />{room.description && <p>{room.description}</p>}<p>Capacity: {room.capacity} · {room.price_per_night} per night</p><ReservationForm user={user} type="hotel" id={room.id} capacity={room.capacity} /></article>) : <p>No rooms currently listed as available.</p>}</> : <><p>Owner: {state.data.owner_name}</p><p>Condition: {state.data.condition} · Seats: {state.data.seating_capacity}</p><p>Road: {state.data.road_price_per_day} per day · Off-road: {state.data.off_road_price_per_day} per day</p><p>Availability is set by the owner; the reservation checks the requested dates.</p><ReservationForm user={user} type="vehicle" id={state.data.id} /></>}
  </>}</section>
}
