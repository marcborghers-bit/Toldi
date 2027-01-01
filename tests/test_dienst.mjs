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
let vrij = true;
const env = { DB: { prepare: q => vraag(q), batch: l => Promise.all(l.map(x => x.run())) }, REM: { limit: async () => ({ success: vrij }) } };
const site = 'https://marcborghers-bit.github.io';
const stuur = async (body, { origin = site, pad = '/tel', method = 'POST' } = {}) =>
  (await worker.fetch(new Request('https://toldi.example' + pad, { method, headers: { Origin: origin }, body: method === 'POST' ? body : undefined }), env)).status;

for (const s of ['web', 'app', 'beurt', 'beurt']) assert.equal(await stuur(s), 204);
for (const s of ['antw 10 8 6 5 1', 'antw 5 0 0 0 5']) assert.equal(await stuur(s), 204);
for (const s of ['antw 0 0 0 0 0', 'antw 5 6 0 0 0', 'antw 5 5 6 0 0', 'antw 5 2 3 3 0', 'antw 5 4 4 1 0', 'antw 5 4 0 0 2', 'antw 5 4 0 0', 'antw 1000 0 0 0 0', 'antw -1 0 0 0 0']) assert.equal(await stuur(s), 400, s);
for (const s of ['poll ja nl', 'poll ja nl', 'poll nee nl', 'poll nee sr', 'poll later sr', 'poll later fr', 'poll ja nl -fr']) assert.equal(await stuur(s), 204);
for (const s of ['poll ja', 'poll ja xx', 'poll misschien nl', 'poll ja nl 1', 'poll ja nl -xx', 'poll later nl -fr']) assert.equal(await stuur(s), 400, s);
for (const s of ['speler nl 3', 'speler nl 3', 'speler sr 3', 'speler nl 2', 'speler fr 1']) assert.equal(await stuur(s), 204);
for (const s of ['speler nl', 'speler nl 4', 'speler nl 0', 'speler xx 1', 'speler nl 1 ']) assert.equal(await stuur(s), 400, s);
vrij = false;
assert.equal(await stuur('beurt'), 429);
vrij = true;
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
const cellen = [...html.matchAll(/<tr><th scope="row">(.*?)<\/th><td>([^<]*)<\/td><td>([^<]*)<\/td><td>([^<]*)<\/td><td>([^<]*)<\/td><\/tr>/g)].map(m => m.slice(1));
const talen = cellen.splice(4).map(c => c.join(' '));
assert.equal(status, 200);
assert.match(html, /Updated at \d\d:\d\d\./);
const antw = [...html.matchAll(/<tr><th scope="row">([^<]*)<\/th>((?:<td>[^<]*(?:<br>[^<]*)?<\/td>){5})<\/tr>/g)].map(x => x[2].match(/[^<>]+(?=<)/g).filter(y => !/^\/?(td|br)$/.test(y)));
assert.deepEqual(antw.slice(0, 2), [['15', '8', '53%', '83%', '33%', '6'], ['15', '8', '53%', '83%', '33%', '6']]);
assert.deepEqual(cellen.map(c => c.slice(1)), [['1', '1', '1,236', '3'], ['1', '1', '2', '5'], ['0', '0', '0', '–'], ['0', '0', '1,234', '–']]);
assert.ok(cellen[0][0].startsWith('Total since') && cellen[1][0] === 'Today');
assert.deepEqual(talen, ['All languages 5 4 3 100%', 'Dutch 3 3 2 67%', 'French 1 0 0 0%', 'English 0 0 0 0%', 'German 0 0 0 0%', 'Russian 0 0 0 0%', 'Serbian 1 1 1 33%']);
const poll = [...html.matchAll(/<tr><th scope="row">([^<]*)<\/th><td>(\d+)<\/td><td>(\d+)<\/td><td>(\d+)<\/td><td>(\d+)<\/td><td>([^<]*)<\/td><\/tr>/g)].map(x => x.slice(1).join(' '));
assert.deepEqual(poll, ['All languages 3 2 1 6 60%', 'Dutch 3 1 0 4 75%', 'French 0 0 0 0 –', 'English 0 0 0 0 –', 'German 0 0 0 0 –', 'Russian 0 0 0 0 –', 'Serbian 0 1 1 2 0%']);
db.exec('DELETE FROM tellers; DELETE FROM antwoorden; DELETE FROM spelers');
assert.equal((await pagina('?code=geheim'))[0], 200);
console.log('Dienst in orde');
