import React, { useCallback, useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'

function token() { return document.cookie.split('; ').find(part => part.startsWith('csrftoken='))?.split('=')[1] || '' }

export default function EsewaReturn() {
  const { transactionId } = useParams()
  const [params] = useSearchParams()
  const [status, setStatus] = useState('checking')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const check = useCallback(async (data) => {
    setBusy(true); setMessage('')
    try {
      const response = await fetch(`/api/bookings/esewa/${encodeURIComponent(transactionId)}/check/`, {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token() }, body: JSON.stringify(data ? { data } : {}),
      })
      const result = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(result.detail || Object.values(result).flat().join(' ') || 'Unable to check payment status.')
      setStatus(result.status)
    } catch (error) { setStatus('uncertain'); setMessage(error.message) } finally { setBusy(false) }
  }, [transactionId])
  const returnData = params.get('data')
  useEffect(() => { check(returnData) }, [check, returnData])
  const text = {
    checking: 'Checking with eSewa…', paid: 'Your eSewa test payment was verified and the booking is confirmed.',
    failed: 'eSewa reports this test payment was cancelled. You may cancel the unpaid reservation.',
    pending: 'The test payment is still pending. Do not pay again until its status is clear.',
    uncertain: 'The test payment could not be verified yet. Do not pay again; check its status or contact the administrator.',
    needs_review: 'The payment needs administrator review. Do not pay again. The booking may not be confirmed.',
  }
  return <section><h1>eSewa test payment</h1><p role="status">{text[status] || text.uncertain}</p>{message && <p role="alert">{message}</p>}{!['paid', 'failed'].includes(status) && <button disabled={busy} onClick={() => check()}>{busy ? 'Checking…' : 'Check payment status'}</button>}<p><Link to="/bookings">Return to bookings</Link></p></section>
}
