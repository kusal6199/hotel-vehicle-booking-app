import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import './style.css'
import HotelManager from './HotelManager'
import VehicleManager from './VehicleManager'
import { CatalogDetail, CatalogList } from './Catalog'
import { BookingList } from './Bookings'
import { Conversation, ConversationList } from './Conversations'
import AdminDashboard from './AdminDashboard'
import { PolicyPage } from './Policy'
import Home from './Home'

function csrfToken() {
  return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || ''
}

async function request(path, data) {
  const response = await fetch(`/api/auth/${path}`, data ? {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }, body: JSON.stringify(data),
  } : {})
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.error || Object.values(result.errors || {}).flat().join(' ') || 'Request failed. Please try again.')
  return result
}

function AuthForm({ register, onUser }) {
  const [values, setValues] = useState({ username: '', email: '', password: '', password1: '', password2: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const fields = register ? [['username', 'Username', 'text'], ['email', 'Email (optional)', 'email'], ['password1', 'Password', 'password'], ['password2', 'Confirm password', 'password']] : [['username', 'Username', 'text'], ['password', 'Password', 'password']]
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { const result = await request(register ? 'register/' : 'login/', values); onUser(result.user) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <section><h1>{register ? 'Create an account' : 'Sign in'}</h1><form onSubmit={submit}>
    {fields.map(([name, label, type]) => <label key={name}>{label}<input name={name} type={type} value={values[name]} required={name !== 'email'} autoComplete={name === 'password2' ? 'new-password' : name === 'password1' ? 'new-password' : name === 'password' ? 'current-password' : name} onChange={event => setValues({ ...values, [name]: event.target.value })} /></label>)}
    {error && <p role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Please wait…' : register ? 'Register' : 'Sign in'}</button>
  </form><p><Link to={register ? '/login' : '/register'}>{register ? 'Already have an account? Sign in' : 'Need an account? Register'}</Link></p></section>
}

function Protected({ user, children }) {
  return user ? children : <Navigate to="/login" replace />
}

function Dashboard({ user }) {
  const [message, setMessage] = useState('Checking access…')
  useEffect(() => { request('dashboard/').then(() => setMessage('Your account is ready. View your relevant bookings below.')).catch(err => setMessage(err.message)) }, [])
  return <section><h1>Welcome, {user.username}</h1><p>Account role: {user.role.replaceAll('_', ' ')}</p><p role="status">{message}</p><p><Link to="/bookings">View bookings</Link></p>{['customer', 'vehicle_owner'].includes(user.role) && <p><Link to="/conversations">Messages and fare offers</Link></p>}{['hotel_owner', 'super_admin'].includes(user.role) && <p><Link to="/manage-hotels">Manage hotels and rooms</Link></p>}{['vehicle_owner', 'super_admin'].includes(user.role) && <p><Link to="/manage-vehicles">Manage vehicles</Link></p>}</section>
}

function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => { request('session/').then(result => setUser(result.user)).catch(() => setError('Unable to connect to the server. Refresh to retry.')).finally(() => setLoading(false)) }, [])
  async function signOut() {
    try { await request('logout/', {}); setUser(null) } catch (err) { setError(err.message) }
  }
  if (loading) return <main><p role="status">Loading…</p></main>
  if (error && !user) return <main><p role="alert">{error}</p></main>
  return <><header className="site-header"><nav aria-label="Main navigation"><Link className="brand" to="/"><span className="brand-mark" aria-hidden="true">✦</span><span>STAY<span className="brand-accent">&amp;</span>GO<small>STAYS &amp; JOURNEYS</small></span></Link><div className="nav-links"><Link to="/hotels">Hotels</Link><Link to="/vehicles">Vehicles</Link>{user ? <><Link to="/dashboard">Dashboard</Link><button onClick={signOut}>Sign out</button></> : <><Link to="/login">Sign in</Link><Link className="nav-register" to="/register">Create account</Link></>}</div></nav></header><main>{error && <p role="alert">{error}</p>}<Routes>
    <Route path="/" element={<Home />} />
    <Route path="/hotels" element={<CatalogList type="hotels" />} />
    <Route path="/hotels/:id" element={<CatalogDetail type="hotels" user={user} />} />
    <Route path="/vehicles" element={<CatalogList type="vehicles" />} />
    <Route path="/vehicles/:id" element={<CatalogDetail type="vehicles" user={user} />} />
    <Route path="/terms" element={<PolicyPage />} />
    <Route path="/cancellation-policy" element={<PolicyPage cancellation />} />
    <Route path="/login" element={user ? <Navigate to="/dashboard" replace /> : <AuthForm key="login" onUser={setUser} />} />
    <Route path="/register" element={user ? <Navigate to="/dashboard" replace /> : <AuthForm key="register" register onUser={setUser} />} />
    <Route path="/bookings" element={<Protected user={user}><BookingList user={user} /></Protected>} />
    <Route path="/conversations" element={<Protected user={user}><ConversationList /></Protected>} />
    <Route path="/conversations/:id" element={<Protected user={user}><Conversation user={user} /></Protected>} />
    <Route path="/dashboard" element={<Protected user={user}>{user?.role === 'super_admin' ? <Navigate to="/admin-dashboard" replace /> : <Dashboard user={user} />}</Protected>} />
    <Route path="/admin-dashboard" element={<Protected user={user}>{user?.role === 'super_admin' ? <AdminDashboard user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/admin-dashboard/:page" element={<Protected user={user}>{user?.role === 'super_admin' ? <AdminDashboard user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/manage-hotels" element={<Protected user={user}>{user && ['hotel_owner', 'super_admin'].includes(user.role) ? <HotelManager user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/manage-vehicles" element={<Protected user={user}>{user && ['vehicle_owner', 'super_admin'].includes(user.role) ? <VehicleManager user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="*" element={<section><h1>Page not found</h1><Link to="/">Go home</Link></section>} />
  </Routes></main><footer className="site-footer"><div><div><Link className="footer-brand" to="/">STAY&amp;GO</Link><p>Plan a stay. Find your way.</p><p>Academic demonstration · Payments and refunds are simulated.</p></div><div><h2>Explore</h2><Link to="/hotels">Hotels</Link><Link to="/vehicles">Vehicles</Link></div><div><h2>Information</h2><Link to="/terms">Terms and conditions</Link><Link to="/cancellation-policy">Cancellation policy</Link></div></div></footer></>
}
createRoot(document.getElementById('root')).render(<BrowserRouter><App /></BrowserRouter>)
