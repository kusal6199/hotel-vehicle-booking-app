import { test } from 'node:test'
import assert from 'node:assert/strict'
import { hotelPage } from '../src/hotelManagement.js'

const hotels = Array.from({ length: 101 }, (_, index) => ({
  id: index + 1, name: `Hotel ${index + 1}`, location: index === 100 ? 'Pokhara' : 'Kathmandu', owner_name: index === 100 ? 'Maya' : 'Hari',
}))

test('hotel list paginates a large collection and clamps a page after deletion', () => {
  const first = hotelPage(hotels, '', 1)
  assert.equal(first.count, 101)
  assert.equal(first.pages, 11)
  assert.deepEqual(first.visible.map(hotel => hotel.id), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
  const last = hotelPage(hotels.slice(0, 100), '', 11)
  assert.equal(last.currentPage, 10)
  assert.equal(last.visible.at(-1).id, 100)
})

test('search matches names, locations and owners without case or surrounding spaces', () => {
  for (const query of [' hotel 101 ', ' POKHARA ', ' maya ']) {
    const result = hotelPage(hotels, query, 1)
    assert.deepEqual(result.visible.map(hotel => hotel.id), [101])
  }
  assert.equal(hotelPage(hotels, 'missing', 1).count, 0)
})
