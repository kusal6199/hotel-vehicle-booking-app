import React, { useEffect, useState } from 'react'

function csrf() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }

export function RatingSummary({ average, count }) {
  return <p className="review-summary">{count ? <><strong>{Number(average).toFixed(1)} / 5</strong> · {count} {count === 1 ? 'review' : 'reviews'}</> : 'No reviews yet'}</p>
}

function ReviewForm({ bookingId, target }) {
  const [review, setReview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [rating, setRating] = useState('')
  const [comment, setComment] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    fetch(`/api/reviews/bookings/${bookingId}/?target=${target}`, { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error('Unable to load your review.')
      return response.json()
    }).then(data => setReview(data.review)).catch(err => { if (err.name !== 'AbortError') setError(err.message) }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [bookingId, target])
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try {
      const response = await fetch(`/api/reviews/bookings/${bookingId}/?target=${target}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() }, body: JSON.stringify({ rating: Number(rating), comment }) })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || Object.values(data).flat().join(' ') || 'Unable to submit your review.')
      setReview(data)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  if (loading) return <p role="status">Loading review…</p>
  if (review) return <div className="review-item"><h3>Your {target} review</h3><p>{review.rating} / 5 stars</p><p>{review.comment}</p></div>
  return <form className="review-form" onSubmit={submit}><h3>Review the {target}</h3><p>Your review will be visible to other customers.</p><fieldset className="rating-choices"><legend>Rating for the {target}</legend>{[1, 2, 3, 4, 5].map(value => <label key={value}><input type="radio" name={`rating-${bookingId}-${target}`} value={value} checked={rating === String(value)} onChange={event => setRating(event.target.value)} required /> <span aria-hidden="true">★</span> {value} {value === 1 ? 'star' : 'stars'}</label>)}</fieldset><label>Your {target} review<textarea maxLength="2000" required value={comment} onChange={event => setComment(event.target.value)} /></label>{error && <p role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Submitting…' : `Submit ${target} review`}</button></form>
}

export function BookingReview({ bookingId, room }) {
  return <div className="booking-reviews">{(room ? ['hotel', 'room'] : ['vehicle']).map(target => <ReviewForm key={target} bookingId={bookingId} target={target} />)}</div>
}

export function ListingReviews({ type, id }) {
  const [state, setState] = useState({ loading: true, data: null, error: '' })
  const [page, setPage] = useState(1)
  useEffect(() => {
    const controller = new AbortController()
    fetch(`/api/reviews/${type}/${id}/?page=${page}`, { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error('Unable to load reviews.')
      return response.json()
    }).then(data => setState({ loading: false, data, error: '' })).catch(err => { if (err.name !== 'AbortError') setState({ loading: false, data: null, error: err.message }) })
    return () => controller.abort()
  }, [type, id, page])
  return <div className="listing-reviews">{type === 'rooms' ? <h3>Room reviews</h3> : <h2>Guest reviews</h2>}{state.loading ? <p role="status">Loading reviews…</p> : state.error ? <p role="alert">{state.error}</p> : state.data.results.length ? <>{state.data.results.map(review => <article className="review-item" key={review.id}><p><strong>{review.rating} / 5 stars</strong> · {review.customer_name} · {new Date(review.created_at).toLocaleDateString()}</p><p>{review.comment}</p></article>)}<div className="actions">{state.data.previous && <button onClick={() => { setState({ loading: true }); setPage(page - 1) }}>Previous reviews</button>}{state.data.next && <button onClick={() => { setState({ loading: true }); setPage(page + 1) }}>More reviews</button>}</div></> : <p>No reviews yet.</p>}</div>
}

export function RoomReviews({ room }) {
  const [open, setOpen] = useState(false)
  return <div><RatingSummary average={room.average_rating} count={room.review_count} /><details onToggle={event => setOpen(event.currentTarget.open)}><summary>Read reviews for {room.name}</summary>{open && <ListingReviews type="rooms" id={room.id} />}</details></div>
}
