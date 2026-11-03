// Only public listing detail routes and known booking anchors are allowed.
export function safeBookingReturn(value) {
  if (typeof value !== 'string') return null
  return /^\/hotels\/[1-9]\d*#reserve-room-[1-9]\d*$/.test(value) || /^\/vehicles\/[1-9]\d*#vehicle-reservation$/.test(value) ? value : null
}

export function bookingReturnPath(type, listingId, roomId) {
  return safeBookingReturn(type === 'hotel' ? `/hotels/${listingId}#reserve-room-${roomId}` : `/vehicles/${listingId}#vehicle-reservation`)
}

export function destinationAfterAuth(user, candidate) {
  const returnTo = safeBookingReturn(candidate)
  return user?.role === 'customer' && returnTo ? { path: returnTo, state: { bookingReturn: true } } : { path: '/dashboard', state: null }
}
