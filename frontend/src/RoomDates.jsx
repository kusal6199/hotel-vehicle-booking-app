import React, { useEffect, useState } from 'react'
import { addDays, dateInStay, kathmanduToday, monthDays, moveMonth } from './roomDates'

export default function RoomDates({ roomId, checkIn, checkOut, onChange }) {
  const today = kathmanduToday()
  const [month, setMonth] = useState(today.slice(0, 7))
  const [open, setOpen] = useState(false)
  const [availability, setAvailability] = useState({ month: '', nights: [], error: '' })
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    fetch(`/api/bookings/rooms/${roomId}/availability/?month=${month}`, { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error('Could not load reserved dates. You can still check your dates when you review the booking.')
      return response.json()
    }).then(data => setAvailability({ month, nights: data.occupied_nights, error: '' })).catch(error => {
      if (error.name !== 'AbortError') setAvailability({ month, nights: [], error: error.message })
    })
    return () => controller.abort()
  }, [roomId, month, open])
  const loaded = availability.month === month
  const nights = new Set(loaded ? availability.nights : [])
  const days = monthDays(month)
  const monthName = new Intl.DateTimeFormat('en', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${month}-01T00:00:00Z`))
  function changeStart(value) {
    onChange(value, checkOut && checkOut > value ? checkOut : '')
    if (value) { setMonth(value.slice(0, 7)); setOpen(true) }
  }
  function choose(day) {
    if (!checkIn || checkOut || day <= checkIn) {
      if (!nights.has(day)) onChange(day, '')
    } else {
      onChange(checkIn, day)
    }
  }
  return <div className="room-dates">
    <label>Check-in date<input name="check_in" type="date" value={checkIn} min={today} required onChange={event => changeStart(event.target.value)} /></label>
    <label>Check-out date<input name="check_out" type="date" value={checkOut} min={checkIn ? addDays(checkIn, 1) : today} required onChange={event => { const value = event.target.value; onChange(checkIn, value); if (value) { setMonth(value.slice(0, 7)); setOpen(true) } }} /></label>
    <button type="button" className="secondary-button" aria-expanded={open} onClick={() => setOpen(value => !value)}>{open ? 'Hide room calendar' : 'Show room calendar'}</button>
    {open && <div className="room-calendar">
      <div className="room-calendar-header"><button type="button" className="secondary-button" aria-label="Previous month" disabled={month <= '2000-01'} onClick={() => setMonth(moveMonth(month, -1))}>‹</button><strong aria-live="polite">{monthName}</strong><button type="button" className="secondary-button" aria-label="Next month" disabled={month >= '2099-12'} onClick={() => setMonth(moveMonth(month, 1))}>›</button></div>
      <p>{!checkIn || checkOut ? 'Choose a check-in date.' : 'Choose a check-out date. Your check-in remains highlighted.'}</p>
      {!loaded ? <p role="status">Loading reserved dates…</p> : availability.error ? <p role="alert">{availability.error}</p> : <p className="room-calendar-key"><span className="calendar-key-selected">Selected stay</span> <span className="calendar-key-occupied">Reserved night</span></p>}
      <table aria-label={`Room dates for ${monthName}`}><thead><tr>{['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(day => <th scope="col" key={day}>{day}</th>)}</tr></thead><tbody>{Array.from({ length: Math.ceil(days.length / 7) }, (_, row) => <tr key={row}>{days.slice(row * 7, row * 7 + 7).map((day, column) => {
        if (!day) return <td key={`empty-${column}`} />
        const occupied = nights.has(day)
        const selected = day === checkIn || day === checkOut
        const canCheckout = !!checkIn && !checkOut && day > checkIn
        const disabled = day < today || !loaded || (occupied && !canCheckout)
        const label = `${day}${day === checkIn ? ', selected check-in' : day === checkOut ? ', selected check-out' : dateInStay(day, checkIn, checkOut) ? ', selected stay' : ''}${availability.error ? ', availability unavailable' : occupied ? ', reserved night' : ', no reservation shown'}`
        return <td key={day}><button type="button" className={`calendar-day${occupied ? ' is-occupied' : ''}${selected ? ' is-selected' : ''}${dateInStay(day, checkIn, checkOut) ? ' in-stay' : ''}`} aria-label={label} aria-pressed={selected} disabled={disabled} onClick={() => choose(day)}>{Number(day.slice(-2))}</button></td>
      })}</tr>)}</tbody></table>
      <p>Reserved nights include active holds. A check-out can fall on the next guest’s check-in date. Availability is checked again when you review your stay.</p>
    </div>}
  </div>
}
