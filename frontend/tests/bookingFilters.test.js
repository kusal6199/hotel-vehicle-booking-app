import test from 'node:test'
import assert from 'node:assert/strict'
import { bookingFilterQuery } from '../src/bookingFilters.js'

test('booking filter submission preserves selected filters, trims search and omits empty fields', () => {
  const query = bookingFilterQuery([['search', '  #42  '], ['type', 'vehicle'], ['status', ''], ['date_from', '2027-01-02'], ['ordering', 'oldest']])
  assert.equal(query.get('search'), '#42')
  assert.equal(query.get('type'), 'vehicle')
  assert.equal(query.get('date_from'), '2027-01-02')
  assert.equal(query.get('ordering'), 'oldest')
  assert.equal(query.has('status'), false)
  assert.equal(query.has('page'), false)
})
