// Controleert de dagtellers met een echte SQLite-databank: node tests/test_dienst.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';

const map = new URL('../dienst/', import.meta.url), db = new DatabaseSync(':memory:');
db.exec(readFileSync(new URL('schema.sql', map), 'utf8'));
const bron = readFileSync(new URL('worker.js', map), 'utf8');
const worker = (await import('data:text/javascript,' + encodeURIComponent(bron))).default;
const env = { DB: { prepare: q => ({ bind: (...a) => ({ run: async () => db.prepare(q).run(...a) }) }) } };
const site = 'https://marcborghers-bit.github.io';
const stuur = async (body, { origin = site, pad = '/tel', method = 'POST' } = {}) =>
  (await worker.fetch(new Request('https://toldi.example' + pad, { method, headers: { Origin: origin }, body: method === 'POST' ? body : undefined }), env)).status;

for (const s of ['web', 'app', 'beurt', 'beurt']) assert.equal(await stuur(s), 204);
assert.equal(await stuur('iets'), 400);
assert.equal(await stuur('web', { origin: 'https://example.com' }), 403);
assert.equal(await stuur('web', { pad: '/' }), 404);
assert.equal(await stuur('', { method: 'GET' }), 405);
const rijen = db.prepare('SELECT * FROM overzicht').all().map(r => ({ ...r }));
assert.equal(rijen.length, 1);
assert.match(rijen[0].dag, /^\d{4}-\d\d-\d\d$/);
assert.deepEqual([rijen[0].nieuw_browser, rijen[0].nieuw_app, rijen[0].oefenbeurten], [1, 1, 2]);
console.log('Dienst in orde');
