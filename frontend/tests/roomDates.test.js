import { test } from 'node:test'
import assert from 'node:assert/strict'
import { addDays, dateInStay, kathmanduToday, monthDays, moveMonth } from '../src/roomDates.js'

test('Kathmandu date and date arithmetic are independent of browser time zone', () => {
  assert.equal(kathmanduToday(new Date('2030-01-01T19:00:00Z')), '2030-01-02')
  assert.equal(addDays('2032-02-28', 1), '2032-02-29')
  assert.equal(addDays('2032-02-29', 1), '2032-03-01')
  assert.equal(moveMonth('2030-12', 1), '2031-01')
})

test('month cells and stay highlight preserve check-out boundary', () => {
  const days = monthDays('2030-02')
  assert.equal(days.filter(Boolean).length, 28)
  assert.equal(days.find(Boolean), '2030-02-01')
  assert.equal(dateInStay('2030-02-02', '2030-02-01', '2030-02-03'), true)
  assert.equal(dateInStay('2030-02-03', '2030-02-01', '2030-02-03'), false)
})
