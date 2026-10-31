import React, { useEffect, useState } from 'react'
import { OwnerSelect, useOwners } from './OwnerSelect'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }
async function api(path, method = 'GET', data) {
  const response = await fetch(`/api/vehicles/${path}`, { method, headers: method === 'GET' ? {} : { 'X-CSRFToken': token() }, body: data })
  const result = response.status === 204 ? null : await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result?.detail || Object.values(result || {}).flat().join(' ') || 'Request failed.')
  return result
}

function VehicleForm({ vehicle, admin, owners, onDone, onCancel }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    if (!data.get('image')?.size) data.delete('image')
    data.set('is_available', data.has('is_available') ? 'true' : 'false')
    try { await api(vehicle ? `${vehicle.id}/` : '', vehicle ? 'PATCH' : 'POST', data); onDone() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form onSubmit={submit} className="management-form"><h2>{vehicle ? `Edit ${vehicle.name}` : 'Add vehicle'}</h2>
    {admin && <OwnerSelect state={owners} label="Vehicle owner" current={vehicle?.owner} />}
    <label>Vehicle name<input name="name" defaultValue={vehicle?.name} maxLength="150" required /></label>
    <label>Location<input name="location" defaultValue={vehicle?.location} maxLength="200" required /></label>
    <label>Description<textarea name="description" defaultValue={vehicle?.description} maxLength="3000" /></label>
    <label>Condition<select name="condition" defaultValue={vehicle?.condition || 'good'}><option value="new">New</option><option value="excellent">Excellent</option><option value="good">Good</option><option value="fair">Fair</option></select></label>
    <label>Seating capacity<input name="seating_capacity" type="number" min="1" max="32767" defaultValue={vehicle?.seating_capacity || 1} required /></label>
    <label>Road price per day<input name="road_price_per_day" type="number" min="0.01" step="0.01" defaultValue={vehicle?.road_price_per_day} required /></label>
    <label>Off-road price per day (higher than road price)<input name="off_road_price_per_day" type="number" min="0.01" step="0.01" defaultValue={vehicle?.off_road_price_per_day} required /></label>
    <label className="checkbox"><input name="is_available" type="checkbox" defaultChecked={vehicle?.is_available ?? true} /> Available for rental</label>
    <label>Vehicle image (JPEG or PNG, up to 5 MB)<input name="image" type="file" accept="image/jpeg,image/png" /></label>
    {error && <p role="alert">{error}</p>}<button disabled={busy || (admin && (owners.loading || !!owners.error || !owners.owners.length))}>{busy ? 'Saving…' : 'Save vehicle'}</button>{vehicle && <button type="button" onClick={onCancel}>Cancel editing</button>}
  </form>
}

export default function VehicleManager({ user }) {
  const [vehicles, setVehicles] = useState(null)
  const [editing, setEditing] = useState(null)
  const [version, setVersion] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const admin = user.role === 'super_admin'
  const owners = useOwners('vehicle_owner', admin)
  function reload() { setEditing(null); setNotice('Vehicle saved.'); setVersion(v => v + 1) }
  useEffect(() => { let active = true; api('').then(data => { if (active) setVehicles(data) }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [version])
  async function remove(vehicle) {
    if (!window.confirm(`Delete ${vehicle.name}?`)) return
    try { await api(`${vehicle.id}/`, 'DELETE'); setEditing(null); setNotice('Vehicle deleted.'); setVersion(v => v + 1) } catch (err) { setError(err.message) }
  }
  return <section><h1>Manage vehicles</h1><p>Availability is a manual setting. Reservations also check the requested dates.</p>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    <VehicleForm key={editing?.id || `new-${version}`} vehicle={editing} admin={admin} owners={owners} onDone={reload} onCancel={() => setEditing(null)} />
    <h2>Vehicles</h2>{vehicles === null ? <p role="status">Loading vehicles…</p> : vehicles.length === 0 ? <p>No vehicles yet.</p> : vehicles.map(vehicle => <article className="room-card" key={vehicle.id}>
      <h3>{vehicle.name}</h3><p>{vehicle.location} · {vehicle.condition} · {vehicle.seating_capacity} seats</p><p>Owner: {vehicle.owner_name}</p><p>Road: {vehicle.road_price_per_day} per day · Off-road: {vehicle.off_road_price_per_day} per day · {vehicle.is_available ? 'Available' : 'Unavailable'}</p>
      {vehicle.image_url && <img className="listing-image" src={vehicle.image_url} alt={vehicle.name} />}
      <div className="actions"><button onClick={() => setEditing(vehicle)}>Edit vehicle</button><button className="danger" onClick={() => remove(vehicle)}>Delete vehicle</button></div>
    </article>)}
  </section>
}
