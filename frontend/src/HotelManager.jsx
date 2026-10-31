import React, { useEffect, useState } from 'react'
import { OwnerSelect, useOwners } from './OwnerSelect'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
async function api(path, method = 'GET', data) {
  const response = await fetch(`/api/hotels/${path}`, { method, headers: method === 'GET' ? {} : { 'X-CSRFToken': token() }, body: data })
  const result = response.status === 204 ? null : await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result?.detail || Object.values(result || {}).flat().join(' ') || 'Request failed.')
  return result
}

function RoomForm({ hotelId, room, onDone }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    if (!data.get('image')?.size) data.delete('image')
    data.set('is_available', data.has('is_available') ? 'true' : 'false')
    try { await api(`${hotelId}/rooms/${room ? `${room.id}/` : ''}`, room ? 'PATCH' : 'POST', data); onDone() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form onSubmit={submit} className="management-form"><h3>{room ? `Edit ${room.name}` : 'Add room'}</h3>
    <label>Room name<input name="name" defaultValue={room?.name} maxLength="100" required /></label>
    <label>Description<textarea name="description" defaultValue={room?.description} maxLength="2000" /></label>
    <label>Capacity<input name="capacity" type="number" min="1" max="32767" defaultValue={room?.capacity || 1} required /></label>
    <label>Price per night<input name="price_per_night" type="number" min="0.01" step="0.01" defaultValue={room?.price_per_night} required /></label>
    <label className="checkbox"><input name="is_available" type="checkbox" defaultChecked={room?.is_available ?? true} /> Available for booking</label>
    <label>Room image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label>
    {error && <p role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Saving…' : 'Save room'}</button>
  </form>
}

function HotelDetails({ hotel, admin, refresh, owners }) {
  const [rooms, setRooms] = useState(null)
  const [editing, setEditing] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [version, setVersion] = useState(0)
  function reload() { setEditing(null); setVersion(v => v + 1) }
  useEffect(() => { let active = true; api(`${hotel.id}/rooms/`).then(data => { if (active) setRooms(data) }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [hotel.id, version])
  async function saveHotel(event) {
    event.preventDefault(); setError('')
    const data = new FormData(event.currentTarget)
    if (!data.get('image')?.size) data.delete('image')
    try { await api(`${hotel.id}/`, 'PATCH', data); setNotice('Hotel saved.'); refresh() } catch (err) { setError(err.message) }
  }
  async function removeRoom(room) {
    if (!window.confirm(`Delete room ${room.name}?`)) return
    try { await api(`${hotel.id}/rooms/${room.id}/`, 'DELETE'); reload() } catch (err) { setError(err.message) }
  }
  async function removeHotel() {
    if (!window.confirm(`Delete ${hotel.name} and its rooms?`)) return
    try { await api(`${hotel.id}/`, 'DELETE'); refresh() } catch (err) { setError(err.message) }
  }
  return <article className="hotel-card"><h2>{hotel.name}</h2><p>{hotel.location} · Owner: {hotel.owner_name}</p>{hotel.image_url && <img className="listing-image" src={hotel.image_url} alt={`${hotel.name}`} />}
    <form onSubmit={saveHotel} className="management-form">
      {admin && <><label>Hotel name<input name="name" defaultValue={hotel.name} required maxLength="150" /></label><label>Location<input name="location" defaultValue={hotel.location} required maxLength="200" /></label><label>Description<textarea name="description" defaultValue={hotel.description} maxLength="3000" /></label><OwnerSelect state={owners} label="Hotel owner" current={hotel.owner} /></>}
      <label>Hotel image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label><button disabled={admin && (owners.loading || !!owners.error || !owners.owners.length)}>Save hotel</button>
    </form>{admin && <button className="danger" onClick={removeHotel}>Delete hotel</button>}
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}<h3>Rooms</h3>{rooms === null ? <p role="status">Loading rooms…</p> : rooms.length === 0 ? <p>No rooms yet.</p> : rooms.map(room => <div className="room-card" key={room.id}><strong>{room.name}</strong><p>Capacity: {room.capacity} · Price: {room.price_per_night} per night · {room.is_available ? 'Available' : 'Unavailable'}</p>{room.image_url && <img className="listing-image" src={room.image_url} alt={room.name} />}<div className="actions"><button onClick={() => setEditing(room)}>Edit room</button><button className="danger" onClick={() => removeRoom(room)}>Delete room</button></div></div>)}
    <RoomForm key={editing?.id || `new-${version}`} hotelId={hotel.id} room={editing} onDone={reload} />{editing && <button onClick={() => setEditing(null)}>Cancel editing</button>}
  </article>
}

export default function HotelManager({ user }) {
  const [hotels, setHotels] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [version, setVersion] = useState(0)
  const admin = user.role === 'super_admin'
  const owners = useOwners('hotel_owner', admin)
  function refresh() { setVersion(v => v + 1) }
  useEffect(() => { let active = true; api('').then(data => { if (active) setHotels(data) }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [version])
  async function createHotel(event) {
    event.preventDefault(); setError(''); const form = event.currentTarget; const data = new FormData(form)
    if (!data.get('image')?.size) data.delete('image')
    try { await api('', 'POST', data); form.reset(); setNotice('Hotel created.'); refresh() } catch (err) { setError(err.message) }
  }
  return <section><h1>Manage hotels and rooms</h1><p>Room availability is a manual setting. Reservations also check the requested dates.</p>
    {admin && <form onSubmit={createHotel} className="management-form"><h2>Add hotel</h2><label>Hotel name<input name="name" maxLength="150" required /></label><label>Location<input name="location" maxLength="200" required /></label><label>Description<textarea name="description" maxLength="3000" /></label><OwnerSelect state={owners} label="Hotel owner" /><label>Hotel image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label><button disabled={owners.loading || !!owners.error || !owners.owners.length}>Add hotel</button></form>}
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}{hotels === null ? <p role="status">Loading hotels…</p> : hotels.length ? hotels.map(hotel => <HotelDetails key={hotel.id} hotel={hotel} admin={admin} owners={owners} refresh={refresh} />) : <p>No hotels assigned.</p>}
  </section>
}
