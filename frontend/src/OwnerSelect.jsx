import React, { useEffect, useState } from 'react'
import { adminApi } from './adminApi'

export function useOwners(role, enabled) {
  const [state, setState] = useState({ loading: enabled, owners: [], error: '' })
  useEffect(() => {
    if (!enabled) return
    let active = true
    adminApi(`users/?role=${role}&eligible=true`).then(owners => { if (active) setState({ loading: false, owners, error: '' }) }).catch(err => { if (active) setState({ loading: false, owners: [], error: err.message }) })
    return () => { active = false }
  }, [role, enabled])
  return state
}

export function OwnerSelect({ state, label, current }) {
  if (state.loading) return <p role="status">Loading owners…</p>
  if (state.error) return <p role="alert">Could not load owners: {state.error}</p>
  const eligible = state.owners.some(owner => owner.id === current)
  return <><label>{label}<select name="owner" defaultValue={eligible ? String(current) : ''} required><option value="">Select an active owner</option>{state.owners.map(owner => <option key={owner.id} value={owner.id}>{owner.username}</option>)}</select></label>{!state.owners.length && <p>No active owners available. Create or activate an owner first.</p>}{current && !eligible && <p>The current owner is inactive or ineligible. Select an active owner to save changes.</p>}</>
}
