import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { RatingSummary } from './Reviews'

export function ListingImage({ item, className = '' }) {
  const [failedUrl, setFailedUrl] = useState(null)
  return item.image_url && failedUrl !== item.image_url
    ? <img className={`listing-photo ${className}`} src={item.image_url} alt={item.name} loading="lazy" onError={() => setFailedUrl(item.image_url)} />
    : <div className={`listing-photo photo-fallback ${className}`} aria-hidden="true"><span>Explore somewhere new</span></div>
}

export function CatalogCard({ item, type }) {
  const hotel = type === 'hotels'
  return <article className="catalog-card">
    <Link className="card-image-link" to={`/${type}/${item.id}`} tabIndex={-1} aria-hidden="true"><ListingImage item={item} /></Link>
    <div className="card-body">{item.name.endsWith('(Demo)') && <p className="card-meta">Demo listing · Illustrative image</p>}<p className="eyebrow">{hotel ? 'Stay' : 'Journey'} · {item.location}</p>
      <h3><Link to={`/${type}/${item.id}`}>{item.name}</Link></h3>
      <RatingSummary average={item.average_rating} count={item.review_count} />
      {item.description && <p className="card-description">{item.description}</p>}
      {hotel ? <p className="card-meta">{item.min_price == null ? 'No rooms currently listed as available' : <>Rooms listed · <strong>From NPR {item.min_price}</strong> / night</>}</p> : <><p className="card-meta">{item.seating_capacity} seats · {item.condition} condition</p><p className="card-meta"><strong>Road NPR {item.road_price_per_day}</strong> / day<br />Off-road NPR {item.off_road_price_per_day} / day</p></>}
      <Link className="card-link" to={`/${type}/${item.id}`}>View details <span aria-hidden="true">→</span><span className="visually-hidden"> for {item.name}</span></Link>
    </div>
  </article>
}
