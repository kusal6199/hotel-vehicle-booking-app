import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const read = path => readFile(new URL(path, import.meta.url), 'utf8')

test('brand assets and favicon are present and scalable', async () => {
  const [light, dark, icon, favicon] = await Promise.all([
    read('../src/assets/brand/aangan-on-light.svg'), read('../src/assets/brand/aangan-on-dark.svg'),
    read('../src/assets/brand/aangan-icon.svg'), read('../public/favicon.svg'),
  ])
  for (const svg of [light, dark, icon, favicon]) assert.match(svg, /<svg[^>]*viewBox=/)
  assert.match(light, /Aangan/)
  assert.match(dark, /Aangan/)
  assert.equal(favicon, icon)
})

test('page title, accessible navigation and favicon reference use the brand', async () => {
  const [page, app] = await Promise.all([read('../index.html'), read('../src/main.jsx')])
  assert.match(page, /<title>Aangan \| Hotel and Vehicle Booking<\/title>/)
  assert.match(page, /href="\/favicon\.svg"/)
  assert.match(app, /aria-label="Aangan home"/)
  assert.match(app, /aria-expanded=\{menuOpen\} aria-controls="primary-navigation"/)
  assert.match(app, /id="primary-navigation"/)
})
