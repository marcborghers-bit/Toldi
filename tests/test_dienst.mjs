// Controleert de dagtellers met een echte SQLite-databank: node tests/test_dienst.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';

const map = new URL('../dienst/', import.meta.url), db = new DatabaseSync(':memory:');
db.exec(readFileSync(new URL('schema.sql', map), 'utf8'));
const bron = readFileSync(new URL('worker.js', map), 'utf8');
const worker = (await import('data:text/javascript,' + encodeURIComponent(bron))).default;
const vraag = (q, a = []) => ({
  bind: (...b) => vraag(q, b), run: async () => db.prepare(q).run(...a),
  all: async () => ({ results: db.prepare(q).all(...a) }), first: async k => { const r = db.prepare(q).get(...a) ?? null; return k ? r?.[k] ?? null : r; },
});
const env = { DB: { prepare: q => vraag(q) } };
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
// de pagina met cijfers gaat alleen open met de juiste code
const pagina = async (code = '') => { const r = await worker.fetch(new Request('https://toldi.example/cijfers' + code), env); return [r.status, await r.text()]; };
assert.equal((await pagina())[0], 403);
assert.equal((await pagina('?code=null'))[0], 403);
db.exec("INSERT INTO instelling VALUES ('cijfers', 'geheim')");
assert.equal((await pagina('?code=fout'))[0], 403);
db.exec("INSERT INTO tellers SELECT date(dag, '-2 day'), 'beurt', 1234 FROM tellers LIMIT 1");
const [status, html] = await pagina('?code=geheim');
const cellen = [...html.matchAll(/<tr><th scope="row">(.*?)<\/th><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td>/g)].map(m => m.slice(1));
assert.equal(status, 200);
assert.deepEqual(cellen.map(c => c.slice(1)), [['1', '1', '1.236'], ['1', '1', '2'], ['0', '0', '0'], ['0', '0', '1.234']]);
assert.ok(cellen[0][0].startsWith('Totaal sinds') && cellen[1][0] === 'Vandaag');
db.exec('DELETE FROM tellers');
assert.equal((await pagina('?code=geheim'))[0], 200);
console.log('Dienst in orde');
