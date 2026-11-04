import test from 'node:test'
import assert from 'node:assert/strict'
import { bookingReturnPath, destinationAfterAuth, safeBookingReturn } from '../src/bookingReturn.js'

test('hotel and vehicle booking destinations retain their selected listing and room', () => {
  assert.equal(bookingReturnPath('hotel', '42', 17), '/hotels/42#reserve-room-17')
  assert.equal(bookingReturnPath('vehicle', '5'), '/vehicles/5#vehicle-reservation')
})

test('customers return after authentication; vendors and unsafe destinations go to dashboard', () => {
  const destination = '/hotels/42#reserve-room-17'
  assert.deepEqual(destinationAfterAuth({ role: 'customer' }, destination), { path: destination, state: { bookingReturn: true } })
  assert.deepEqual(destinationAfterAuth({ role: 'customer' }, '/vehicles/5#vehicle-reservation'), { path: '/vehicles/5#vehicle-reservation', state: { bookingReturn: true } })
  assert.deepEqual(destinationAfterAuth({ role: 'hotel_owner' }, destination), { path: '/dashboard', state: null })
  assert.deepEqual(destinationAfterAuth({ role: 'customer' }, 'https://evil.example'), { path: '/dashboard', state: null })
})

test('authentication return destinations reject external, malformed and unrelated paths', () => {
  for (const value of ['https://evil.example/hotels/1', '//evil.example', '/\\evil.example', '/login', '/hotels/1#vehicle-reservation', '/hotels/1?next=https://evil.example', '/vehicles/0#vehicle-reservation', '/vehicles/1#vehicle-reservation/evil', '/vehicles/%31#vehicle-reservation', null]) {
    assert.equal(safeBookingReturn(value), null)
  }
})
