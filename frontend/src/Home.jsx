import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { CatalogCard } from './CatalogCards'
import { catalogSearchPath } from './catalogSearch'

function Featured({ type, state }) {
  const hotels = type === 'hotels'
  return <section className="home-section" aria-labelledby={`${type}-heading`}><div className="section-heading"><div><p className="eyebrow">{hotels ? 'A PLACE TO UNWIND' : 'THE FREEDOM TO EXPLORE'}</p><h2 id={`${type}-heading`}>Explore {type}</h2><p>{hotels ? 'Find a stay that feels right for your trip.' : 'Find the right vehicle for the road ahead.'}</p></div><Link className="text-link" to={`/${type}`}>View all {type} →</Link></div>
    {state.loading ? <p role="status">Loading {type}…</p> : state.error ? <p role="alert">{state.error}</p> : state.items.length ? <div className="card-grid">{state.items.slice(0, 3).map(item => <CatalogCard key={item.id} item={item} type={type} />)}</div> : <div className="empty-state">No {type} are listed yet. Check back soon.</div>}
  </section>
}

export default function Home() {
  const [mode, setMode] = useState('hotels')
  const [catalog, setCatalog] = useState({ hotels: { loading: true, items: [] }, vehicles: { loading: true, items: [] } })
  const navigate = useNavigate()
  useEffect(() => {
    const controller = new AbortController()
    for (const type of ['hotels', 'vehicles']) {
      fetch(`/api/browse/${type}/`, { signal: controller.signal }).then(response => {
        if (!response.ok) throw new Error(`Unable to load ${type}. Please try again.`)
        return response.json()
      }).then(data => setCatalog(previous => ({ ...previous, [type]: { loading: false, items: data.results } }))).catch(error => {
        if (error.name !== 'AbortError') setCatalog(previous => ({ ...previous, [type]: { loading: false, items: [], error: error.message } }))
      })
    }
    return () => controller.abort()
  }, [])
  function search(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    navigate(catalogSearchPath(mode, form.get('location'), form.get('capacity')))
  }
  const destinations = [...new Map([...catalog.hotels.items.map(item => [item.location, 'hotels']), ...catalog.vehicles.items.map(item => [item.location, 'vehicles'])].filter(([location]) => location)).entries()].slice(0, 6)
  return <div className="home-page">
    <section className="home-hero"><div className="hero-inner"><p className="hero-kicker">STAYS &amp; JOURNEYS, MADE SIMPLE</p><h1>Discover your perfect stay and journey.</h1><p>Find comfortable hotels and vehicles for your next adventure.</p>
      <form className="hero-search" onSubmit={search}><label>Explore<select value={mode} onChange={event => setMode(event.target.value)}><option value="hotels">Hotels</option><option value="vehicles">Vehicles</option></select></label><label>Destination<input name="location" maxLength="200" placeholder="Where are you going?" /></label><label>{mode === 'hotels' ? 'Guests per room' : 'Passengers'}<input name="capacity" type="number" min="1" max="32767" placeholder="Any" /></label><button>Search {mode}</button></form><p className="hero-hint">Choose your travel dates and check availability on the listing page.</p>
    </div></section>
    <div className="home-content"><Featured type="hotels" state={catalog.hotels} /><Featured type="vehicles" state={catalog.vehicles} />
      <section className="home-section destinations"><p className="eyebrow">FIND YOUR NEXT STOP</p><h2>Explore destinations</h2><p>Locations from the listings currently shown in our catalog.</p>{destinations.length ? <div className="destination-list">{destinations.map(([location, type]) => <Link key={location} to={`/${type}?${new URLSearchParams({ location })}`}>{location} <span aria-hidden="true">↗</span></Link>)}</div> : <p>Destinations will appear as listings are added.</p>}</section>
      <section className="home-section"><p className="eyebrow">TRAVEL WITH CLARITY</p><h2>Why choose this platform?</h2><div className="benefit-grid"><div><span>01</span><h3>Compare your options</h3><p>Explore stays and vehicles with clear listed prices.</p></div><div><span>02</span><h3>Review before reserving</h3><p>Check your dates and see a server-calculated price before placing a hold.</p></div><div><span>03</span><h3>Understand the terms</h3><p>Read the booking and cancellation rules before you agree.</p></div></div></section>
      <section className="home-section how-section"><div><p className="eyebrow">A SIMPLE WAY TO PLAN</p><h2>How booking works</h2><p>From browsing to confirmation, each step is easy to follow.</p></div><ol><li>Explore a hotel room or vehicle.</li><li>Choose dates and review the price and availability.</li><li>Accept the terms, reserve, then confirm with a demo payment.</li></ol></section>
      <section className="home-section rules-section"><div><p className="eyebrow">BEFORE YOU BOOK</p><h2>Booking rules, made clear.</h2><p>Eligible paid cancellations before the start have a 5% fee and a 95% simulated refund. Unpaid reservations have no payment fee. Payments are for demonstration only.</p></div><Link className="button-link light-button" to="/cancellation-policy">View cancellation policy</Link></section>
    </div>
  </div>
}
