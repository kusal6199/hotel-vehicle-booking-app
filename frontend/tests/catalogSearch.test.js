import test from 'node:test'
import assert from 'node:assert/strict'
import { catalogSearchPath } from '../src/catalogSearch.js'

test('hotel searches use the supported room capacity filter', () => {
  assert.equal(catalogSearchPath('hotels', '  Kathmandu  ', '2'), '/hotels?location=Kathmandu&guests=2')
})

test('vehicle searches use seats and encode location safely', () => {
  assert.equal(catalogSearchPath('vehicles', 'Pokhara & area', '4'), '/vehicles?location=Pokhara+%26+area&seats=4')
})

test('empty optional filters are omitted', () => {
  assert.equal(catalogSearchPath('hotels', '  ', ''), '/hotels')
})
