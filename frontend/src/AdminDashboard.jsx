import React, { useEffect, useState } from 'react'
import { Link, NavLink, useParams } from 'react-router-dom'
import { adminApi } from './adminApi'
import HotelManager from './HotelManager'
import VehicleManager from './VehicleManager'
import { BookingList } from './Bookings'
import BookingDashboard from './BookingDashboard'

const names = { customer: 'Customer', hotel_owner: 'Hotel owner', vehicle_owner: 'Vehicle owner', super_admin: 'Super admin' }
const links = [['', 'Overview'], ['users', 'Manage users'], ['hotel-owners', 'Hotel owners'], ['vehicle-owners', 'Vehicle owners'], ['hotels', 'Manage hotels'], ['vehicles', 'Manage vehicles'], ['reservations', 'Reservations']]

function Overview() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => { let active = true; adminApi('overview/').then(value => { if (active) setData(value) }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [])
  const cards = [['users', 'Users', 'users'], ['customers', 'Customers', 'users'], ['hotel_owners', 'Hotel owners', 'hotel-owners'], ['vehicle_owners', 'Vehicle owners', 'vehicle-owners'], ['hotels', 'Hotels', 'hotels'], ['available_rooms', 'Available rooms', 'hotels'], ['vehicles', 'Vehicles', 'vehicles'], ['reservations', 'Reservations', 'reservations']]
  return <section><h1>Super admin overview</h1><p>Manage accounts, listings and reservations from one place.</p>{error ? <p role="alert">{error}</p> : !data ? <p role="status">Loading overview…</p> : <div className="overview-grid">{cards.map(([key, label, path]) => <Link className="overview-card" key={key} to={`/admin-dashboard/${path}`}><span>{label}</span><strong>{data[key]}</strong></Link>)}</div>}<BookingDashboard admin /></section>
}

function CreateVendor({ role, onCreated }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form).entries())
    if (role) data.role = role
    try { await adminApi('users/', 'POST', data); form.reset(); onCreated(`Created ${data.username}.`) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <form onSubmit={submit} className="management-form"><h2>Create {role ? names[role].toLowerCase() : 'vendor account'}</h2>
    {!role && <label>Vendor type<select name="role" required><option value="hotel_owner">Hotel owner</option><option value="vehicle_owner">Vehicle owner</option></select></label>}
    <label>Username<input name="username" maxLength="150" autoComplete="off" required /></label><label>Email<input name="email" type="email" autoComplete="off" /></label>
    <label>Password<input name="password1" type="password" autoComplete="new-password" required /></label><label>Confirm password<input name="password2" type="password" autoComplete="new-password" required /></label>
    <p>Use a strong password; Django checks its strength before creating the account.</p>{error && <p role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
  </form>
}

function Users({ role }) {
  const [users, setUsers] = useState(null)
  const [filters, setFilters] = useState({ search: '', status: '', role: '' })
  const [version, setVersion] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const query = new URLSearchParams(Object.entries({ ...filters, role: role || filters.role }).filter(([, value]) => value)).toString()
  useEffect(() => { let active = true; adminApi(`users/?${query}`).then(value => { if (active) { setUsers(value); setError('') } }).catch(err => { if (active) setError(err.message) }); return () => { active = false } }, [query, version])
  function search(event) { event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget).entries()); setUsers(null); setFilters({ search: data.search || '', role: data.role || '', status: data.status || '' }); setVersion(v => v + 1) }
  async function change(user, data) {
    setBusy(true); setError(''); setNotice('')
    try { await adminApi(`users/${user.id}/`, 'PATCH', data); setNotice(`Updated ${user.username}.`); setVersion(v => v + 1) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <section><h1>{role ? `${names[role]}s` : 'Manage users'}</h1><p>Search accounts, update roles or change account status. Reassign listings before changing an owner’s role.</p>
    <form onSubmit={search} className="admin-filter"><label>Search username or email<input name="search" defaultValue={filters.search} /></label>{!role && <label>Role<select name="role" defaultValue={filters.role}><option value="">All roles</option>{Object.entries(names).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>}<label>Status<select name="status" defaultValue={filters.status}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label><button>Search</button></form>
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}{!users ? <p role="status">Loading accounts…</p> : !users.length ? <p>No accounts found.</p> : <div className="table-wrap"><table><thead><tr><th>Username</th><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead><tbody>{users.map(account => <tr key={account.id}><td>{account.username}</td><td>{account.email || '—'}</td><td>{account.role === 'super_admin' ? 'Super admin' : <select aria-label={`Role for ${account.username}`} value={account.role} disabled={busy} onChange={event => change(account, { role: event.target.value })}>{Object.entries(names).filter(([value]) => value !== 'super_admin').map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>}</td><td>{account.is_active ? 'Active' : 'Inactive'}</td><td>{account.role !== 'super_admin' && <button disabled={busy} onClick={() => change(account, { is_active: !account.is_active })}>{account.is_active ? 'Deactivate' : 'Activate'}</button>}</td></tr>)}</tbody></table></div>}
    <CreateVendor role={role} onCreated={message => { setNotice(message); setVersion(v => v + 1) }} />
  </section>
}

export default function AdminDashboard({ user }) {
  const { page = '' } = useParams()
  let content
  if (page === '') content = <Overview />
  else if (page === 'users') content = <Users key="users" />
  else if (page === 'hotel-owners') content = <Users key="hotel" role="hotel_owner" />
  else if (page === 'vehicle-owners') content = <Users key="vehicle" role="vehicle_owner" />
  else if (page === 'hotels') content = <HotelManager user={user} />
  else if (page === 'vehicles') content = <VehicleManager user={user} />
  else if (page === 'reservations') content = <BookingList user={user} />
  else content = <section><h1>Page not found</h1><Link to="/admin-dashboard">Go to overview</Link></section>
  return <div className="admin-layout"><aside className="admin-sidebar"><h2>Aangan administration</h2><nav aria-label="Administration navigation">{links.map(([path, label]) => <NavLink key={label} end to={path ? `/admin-dashboard/${path}` : '/admin-dashboard'}>{label}</NavLink>)}<NavLink to="/reports">Demo reports</NavLink></nav></aside><div className="admin-content">{content}</div></div>
}
