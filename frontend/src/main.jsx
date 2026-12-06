import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './style.css'
import HotelManager from './HotelManager'
import VehicleManager from './VehicleManager'
import { CatalogDetail, CatalogList } from './Catalog'
import { BookingList } from './Bookings'
import { Conversation, ConversationList } from './Conversations'
import AdminDashboard from './AdminDashboard'
import { PolicyPage } from './Policy'
import Home from './Home'
import BookingDashboard from './BookingDashboard'
import Reports from './Reports'
import EsewaReturn from './EsewaReturn'
import logoOnDark from './assets/brand/aangan-on-dark.svg'
import logoOnLight from './assets/brand/aangan-on-light.svg'
import { destinationAfterAuth, safeBookingReturn } from './bookingReturn'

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
  const location = useLocation()
  const navigate = useNavigate()
  const returnTo = safeBookingReturn(location.state?.returnTo)
  const [values, setValues] = useState({ username: '', email: '', password: '', password1: '', password2: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const fields = register ? [['username', 'Username', 'text'], ['email', 'Email (optional)', 'email'], ['password1', 'Password', 'password'], ['password2', 'Confirm password', 'password']] : [['username', 'Username', 'text'], ['password', 'Password', 'password']]
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('')
    try { const result = await request(register ? 'register/' : 'login/', values); const destination = destinationAfterAuth(result.user, returnTo); onUser(result.user); navigate(destination.path, { replace: true, state: destination.state }) }
    catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }
  return <section className="account-panel"><img className="account-logo" src={logoOnLight} alt="Aangan" /><h1>{register ? 'Create an account' : 'Sign in'}</h1><p>{register ? 'Create your Aangan account to plan your next stay or journey.' : 'Welcome back to Aangan.'}</p>{returnTo && <div className="booking-auth-notice" role="status"><strong>Continue your booking</strong><p>Create a customer account to book a hotel room or reserve a vehicle. Already registered? Sign in to continue.</p><p>After signing in, review your dates and booking details again.</p></div>}<form onSubmit={submit}>
    {fields.map(([name, label, type]) => <label key={name}>{label}<input name={name} type={type === 'password' && showPassword ? 'text' : type} value={values[name]} required={name !== 'email'} autoComplete={name === 'password2' ? 'new-password' : name === 'password1' ? 'new-password' : name === 'password' ? 'current-password' : name} onChange={event => setValues({ ...values, [name]: event.target.value })} /></label>)}
    <button type="button" className="password-toggle" aria-pressed={showPassword} onClick={() => setShowPassword(value => !value)}>{showPassword ? 'Hide password' : 'Show password'}</button>
    {error && <p role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Please wait…' : register ? 'Register' : 'Sign in'}</button>
  </form><p><Link to={register ? '/login' : '/register'} state={returnTo ? { returnTo } : null}>{register ? 'Already have an account? Sign in' : 'Need an account? Register'}</Link></p></section>
}

function Protected({ user, children }) {
  return user ? children : <Navigate to="/login" replace />
}

function Dashboard({ user }) {
  const [message, setMessage] = useState('Checking access…')
  useEffect(() => { request('dashboard/').then(() => setMessage('Your account is ready. View your relevant bookings below.')).catch(err => setMessage(err.message)) }, [])
  return <section className="account-dashboard"><p className="eyebrow">YOUR AANGAN ACCOUNT</p><h1>Welcome, {user.username}</h1><p>Account role: {user.role.replaceAll('_', ' ')}</p><p role="status">{message}</p><div className="dashboard-links"><Link to="/bookings"><strong>Bookings</strong><span>View reservations and receipts</span></Link>{['customer', 'vehicle_owner'].includes(user.role) && <Link to="/conversations"><strong>Messages and fare offers</strong><span>View conversations about vehicle bookings</span></Link>}{['hotel_owner', 'super_admin'].includes(user.role) && <Link to="/manage-hotels"><strong>Hotels and rooms</strong><span>Manage your assigned properties</span></Link>}{['vehicle_owner', 'super_admin'].includes(user.role) && <Link to="/manage-vehicles"><strong>Vehicles</strong><span>Manage listings and availability</span></Link>}{['hotel_owner', 'vehicle_owner', 'super_admin'].includes(user.role) && <Link to="/reports"><strong>Demo reports</strong><span>View bookings and simulated payments</span></Link>}</div><BookingDashboard /></section>
}

function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  useEffect(() => { request('session/').then(result => setUser(result.user)).catch(() => setError('Unable to connect to the server. Refresh to retry.')).finally(() => setLoading(false)) }, [])
  async function signOut() {
    try { await request('logout/', {}); setUser(null) } catch (err) { setError(err.message) }
  }
  if (loading) return <main><p role="status">Loading…</p></main>
  if (error && !user) return <main><p role="alert">{error}</p></main>
  return <><header className="site-header"><nav aria-label="Main navigation"><Link className="brand" to="/" aria-label="Aangan home" onClick={() => setMenuOpen(false)}><img src={logoOnDark} alt="" /></Link><button className="menu-toggle" type="button" aria-expanded={menuOpen} aria-controls="primary-navigation" onClick={() => setMenuOpen(open => !open)}>{menuOpen ? 'Close' : 'Menu'}</button><div id="primary-navigation" className={`nav-links${menuOpen ? ' is-open' : ''}`}><NavLink to="/hotels" onClick={() => setMenuOpen(false)}>Hotels</NavLink><NavLink to="/vehicles" onClick={() => setMenuOpen(false)}>Vehicles</NavLink>{user ? <><NavLink to={user.role === 'super_admin' ? '/admin-dashboard' : '/dashboard'} onClick={() => setMenuOpen(false)}>Dashboard</NavLink><button type="button" onClick={() => { setMenuOpen(false); signOut() }}>Sign out</button></> : <><NavLink to="/login" onClick={() => setMenuOpen(false)}>Sign in</NavLink><NavLink className="nav-register" to="/register" onClick={() => setMenuOpen(false)}>Create account</NavLink></>}</div></nav></header><main>{error && <p role="alert">{error}</p>}<Routes>
    <Route path="/" element={<Home />} />
    <Route path="/hotels" element={<CatalogList type="hotels" />} />
    <Route path="/hotels/:id" element={<CatalogDetail type="hotels" user={user} />} />
    <Route path="/vehicles" element={<CatalogList type="vehicles" />} />
    <Route path="/vehicles/:id" element={<CatalogDetail type="vehicles" user={user} />} />
    <Route path="/terms" element={<PolicyPage />} />
    <Route path="/cancellation-policy" element={<PolicyPage cancellation />} />
    <Route path="/login" element={user ? <Navigate to="/dashboard" replace /> : <AuthForm key="login" onUser={setUser} />} />
    <Route path="/register" element={user ? <Navigate to="/dashboard" replace /> : <AuthForm key="register" register onUser={setUser} />} />
    <Route path="/esewa/return/:transactionId" element={<Protected user={user}><EsewaReturn /></Protected>} />
    <Route path="/bookings" element={<Protected user={user}><BookingList user={user} /></Protected>} />
    <Route path="/reports" element={<Protected user={user}>{user && ['hotel_owner', 'vehicle_owner', 'super_admin'].includes(user.role) ? <Reports /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/conversations" element={<Protected user={user}><ConversationList /></Protected>} />
    <Route path="/conversations/:id" element={<Protected user={user}><Conversation user={user} /></Protected>} />
    <Route path="/dashboard" element={<Protected user={user}>{user?.role === 'super_admin' ? <Navigate to="/admin-dashboard" replace /> : <Dashboard user={user} />}</Protected>} />
    <Route path="/admin-dashboard" element={<Protected user={user}>{user?.role === 'super_admin' ? <AdminDashboard user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/admin-dashboard/:page" element={<Protected user={user}>{user?.role === 'super_admin' ? <AdminDashboard user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/manage-hotels" element={<Protected user={user}>{user && ['hotel_owner', 'super_admin'].includes(user.role) ? <HotelManager user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="/manage-vehicles" element={<Protected user={user}>{user && ['vehicle_owner', 'super_admin'].includes(user.role) ? <VehicleManager user={user} /> : <section><h1>Access denied</h1></section>}</Protected>} />
    <Route path="*" element={<section><h1>Page not found</h1><Link to="/">Go home</Link></section>} />
  </Routes></main><footer className="site-footer"><div><div><Link className="footer-brand" to="/" aria-label="Aangan home"><img src={logoOnDark} alt="" /></Link><p>Stays and journeys, together.</p><p>Academic demonstration · Payments and refunds are simulated.</p></div><div><h2>Explore</h2><Link to="/hotels">Hotels</Link><Link to="/vehicles">Vehicles</Link></div><div><h2>Information</h2><Link to="/terms">Terms and conditions</Link><Link to="/cancellation-policy">Cancellation policy</Link></div></div></footer></>
}
createRoot(document.getElementById('root')).render(<BrowserRouter><App /></BrowserRouter>)
