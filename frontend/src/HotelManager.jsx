import React, { useEffect, useState } from 'react'
import { OwnerSelect, useOwners } from './OwnerSelect'
import { HOTEL_PAGE_SIZE, hotelPage } from './hotelManagement'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
async function api(path, method = 'GET', data) {
  const response = await fetch(`/api/hotels/${path}`, { method, headers: method === 'GET' ? {} : { 'X-CSRFToken': token() }, body: data })
  const result = response.status === 204 ? null : await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result?.detail || Object.values(result || {}).flat().join(' ') || 'Request failed.')
  return result
}

function RoomForm({ hotelId, room, onDone, onCancel }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    if (!data.get('image')?.size) data.delete('image')
    data.set('is_available', data.has('is_available') ? 'true' : 'false')
    try { await api(`${hotelId}/rooms/${room ? `${room.id}/` : ''}`, room ? 'PATCH' : 'POST', data); onDone(room ? 'Room saved.' : 'Room added.') }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form onSubmit={submit} className="management-form"><h3>{room ? `Edit ${room.name}` : 'Add room'}</h3>
    <label>Room name<input name="name" defaultValue={room?.name} maxLength="100" required /></label>
    <label>Description<textarea name="description" defaultValue={room?.description} maxLength="2000" /></label>
    <label>Capacity<input name="capacity" type="number" min="1" max="32767" defaultValue={room?.capacity || 1} required /></label>
    <label>Price per night<input name="price_per_night" type="number" min="0.01" step="0.01" defaultValue={room?.price_per_night} required /></label>
    <label className="checkbox"><input name="is_available" type="checkbox" defaultChecked={room?.is_available ?? true} /> Available for booking</label>
    <label>Room image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label>
    {error && <p role="alert">{error}</p>}<div className="actions"><button disabled={busy}>{busy ? 'Saving…' : 'Save room'}</button><button type="button" className="secondary-button" onClick={onCancel} disabled={busy}>Cancel</button></div>
  </form>
}

function HotelDetails({ hotel, admin, refresh, owners }) {
  const [rooms, setRooms] = useState(null)
  const [roomForm, setRoomForm] = useState(null)
  const [editingHotel, setEditingHotel] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [version, setVersion] = useState(0)
  const [busy, setBusy] = useState(false)
  function reload(message) { setRoomForm(null); setNotice(message); setError(''); setVersion(v => v + 1) }
  useEffect(() => {
    let active = true
    api(`${hotel.id}/rooms/`).then(data => { if (active) setRooms(data) }).catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [hotel.id, version])
  async function saveHotel(event) {
    event.preventDefault(); setError(''); setBusy(true)
    const data = new FormData(event.currentTarget)
    if (!data.get('image')?.size) data.delete('image')
    try { await api(`${hotel.id}/`, 'PATCH', data); setNotice('Hotel saved.'); setEditingHotel(false); refresh() } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function removeRoom(room) {
    if (!window.confirm(`Delete room ${room.name}?`)) return
    setError('')
    try { await api(`${hotel.id}/rooms/${room.id}/`, 'DELETE'); reload('Room deleted.') } catch (err) { setError(err.message) }
  }
  async function removeHotel() {
    if (!window.confirm(`Delete ${hotel.name} and its rooms?`)) return
    setError('')
    try { await api(`${hotel.id}/`, 'DELETE'); refresh('Hotel deleted.') } catch (err) { setError(err.message) }
  }
  return <div className="hotel-details" id={`hotel-details-${hotel.id}`}>
    {hotel.image_url && <img className="listing-image" src={hotel.image_url} alt={hotel.name} />}
    <div className="actions"><button type="button" className="secondary-button" aria-expanded={editingHotel} onClick={() => setEditingHotel(open => !open)}>{editingHotel ? 'Close hotel editing' : admin ? 'Edit hotel' : 'Edit hotel image'}</button>{admin && <button type="button" className="danger" onClick={removeHotel}>Delete hotel</button>}</div>
    {editingHotel && <form onSubmit={saveHotel} className="management-form">
      {admin && <><label>Hotel name<input name="name" defaultValue={hotel.name} required maxLength="150" /></label><label>Location<input name="location" defaultValue={hotel.location} required maxLength="200" /></label><label>Description<textarea name="description" defaultValue={hotel.description} maxLength="3000" /></label><OwnerSelect state={owners} label="Hotel owner" current={hotel.owner} /></>}
      <label>Hotel image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label><button disabled={busy || (admin && (owners.loading || !!owners.error || !owners.owners.length))}>{busy ? 'Saving…' : 'Save hotel'}</button>
    </form>}
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <div className="hotel-room-heading"><h3>Rooms {rooms && `(${rooms.length})`}</h3><button type="button" aria-expanded={roomForm === 'new'} onClick={() => setRoomForm(roomForm === 'new' ? null : 'new')}>{roomForm === 'new' ? 'Close add room' : 'Add room'}</button></div>
    {roomForm === 'new' && <RoomForm hotelId={hotel.id} onDone={reload} onCancel={() => setRoomForm(null)} />}
    {rooms === null ? <p role="status">{error ? 'Could not load rooms.' : 'Loading rooms…'}</p> : rooms.length === 0 ? <p>No rooms yet.</p> : <div className="hotel-room-list">{rooms.map(room => <div className="hotel-room-row" key={room.id}>
      <div className="hotel-room-summary"><div><strong>{room.name}</strong><p>Capacity: {room.capacity} · NPR {room.price_per_night} / night · {room.is_available ? 'Available' : 'Unavailable'}</p></div><div className="actions"><button type="button" className="secondary-button" aria-expanded={roomForm?.id === room.id} onClick={() => setRoomForm(roomForm?.id === room.id ? null : room)}>Edit<span className="visually-hidden"> {room.name}</span></button><button type="button" className="danger" onClick={() => removeRoom(room)}>Delete<span className="visually-hidden"> {room.name}</span></button></div></div>
      {roomForm?.id === room.id && <>{room.image_url && <img className="listing-image" src={room.image_url} alt={room.name} />}<RoomForm key={room.id} hotelId={hotel.id} room={room} onDone={reload} onCancel={() => setRoomForm(null)} /></>}
    </div>)}</div>}
  </div>
}

export default function HotelManager({ user }) {
  const [hotels, setHotels] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [version, setVersion] = useState(0)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [openHotel, setOpenHotel] = useState(null)
  const [addingHotel, setAddingHotel] = useState(false)
  const [busy, setBusy] = useState(false)
  const admin = user.role === 'super_admin'
  const owners = useOwners('hotel_owner', admin)
  function refresh(message) { if (message) { setNotice(message); setOpenHotel(null) } setVersion(v => v + 1) }
  useEffect(() => { let active = true; api('').then(data => { if (active) { setHotels(data); setError('') } }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [version])
  async function createHotel(event) {
    event.preventDefault(); setError(''); setBusy(true); const form = event.currentTarget; const data = new FormData(form)
    if (!data.get('image')?.size) data.delete('image')
    try { await api('', 'POST', data); form.reset(); setAddingHotel(false); setNotice('Hotel created.'); setSearch(''); setPage(1); refresh() } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const { query, count, pages, currentPage, visible } = hotelPage(hotels || [], search, page)
  return <section className="hotel-management"><div className="hotel-management-header"><div><h1>Manage hotels and rooms</h1><p>Find a hotel to manage its rooms. Room availability is a manual setting; reservations also check the requested dates.</p></div>
    {admin && <button type="button" aria-expanded={addingHotel} aria-controls={addingHotel ? 'add-hotel-form' : undefined} onClick={() => setAddingHotel(open => !open)}>{addingHotel ? 'Close add hotel' : 'Add hotel'}</button>}</div>
    {admin && addingHotel && <form id="add-hotel-form" onSubmit={createHotel} className="management-form"><h2>Add hotel</h2><label>Hotel name<input name="name" maxLength="150" required /></label><label>Location<input name="location" maxLength="200" required /></label><label>Description<textarea name="description" maxLength="3000" /></label><OwnerSelect state={owners} label="Hotel owner" /><label>Hotel image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label><button disabled={busy || owners.loading || !!owners.error || !owners.owners.length}>{busy ? 'Adding…' : 'Add hotel'}</button></form>}
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <div className="hotel-search"><label htmlFor="hotel-management-search">Search hotels</label><input id="hotel-management-search" type="search" placeholder="Name, location or owner" value={search} onChange={event => { setSearch(event.target.value); setPage(1); setOpenHotel(null) }} /></div>
    {hotels === null ? <p role="status">{error ? 'Could not load hotels.' : 'Loading hotels…'}</p> : <><p role="status" className="hotel-count">{count} {count === 1 ? 'hotel' : 'hotels'}{query ? ' found' : ''}{count > 0 && ` · Showing ${(currentPage - 1) * HOTEL_PAGE_SIZE + 1}–${Math.min(currentPage * HOTEL_PAGE_SIZE, count)}`}</p>
      {count === 0 ? <p>{query ? 'No hotels match your search.' : 'No hotels assigned.'}</p> : <div className="hotel-list">{visible.map(hotel => <article className="hotel-list-item" key={hotel.id}><div className="hotel-list-summary"><div><h2>{hotel.name}</h2><p>{hotel.location} · Owner: {hotel.owner_name}</p></div><button type="button" aria-expanded={openHotel === hotel.id} aria-controls={openHotel === hotel.id ? `hotel-details-${hotel.id}` : undefined} onClick={() => setOpenHotel(openHotel === hotel.id ? null : hotel.id)}>{openHotel === hotel.id ? 'Close' : 'Manage'}<span className="visually-hidden"> {hotel.name}</span></button></div>{openHotel === hotel.id && <HotelDetails hotel={hotel} admin={admin} owners={owners} refresh={refresh} />}</article>)}</div>}
      {pages > 1 && <div className="hotel-pagination" aria-label="Hotel pages"><button type="button" className="secondary-button" disabled={currentPage === 1} onClick={() => { setPage(currentPage - 1); setOpenHotel(null) }}>Previous</button><span>Page {currentPage} of {pages}</span><button type="button" className="secondary-button" disabled={currentPage === pages} onClick={() => { setPage(currentPage + 1); setOpenHotel(null) }}>Next</button></div>}</>}
  </section>
}
