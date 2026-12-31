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
const env = { DB: { prepare: q => vraag(q) }, REM: { limit: async () => ({ success: vrij }) } };
const site = 'https://marcborghers-bit.github.io';
const stuur = async (body, { origin = site, pad = '/tel', method = 'POST' } = {}) =>
  (await worker.fetch(new Request('https://toldi.example' + pad, { method, headers: { Origin: origin }, body: method === 'POST' ? body : undefined }), env)).status;

for (const s of ['web', 'app', 'beurt', 'beurt']) assert.equal(await stuur(s), 204);
for (const s of ['antw 10 8 6 5 1', 'antw 5 0 0 0 5']) assert.equal(await stuur(s), 204);
for (const s of ['antw 0 0 0 0 0', 'antw 5 6 0 0 0', 'antw 5 5 6 0 0', 'antw 5 2 3 3 0', 'antw 5 4 4 1 0', 'antw 5 4 0 0 2', 'antw 5 4 0 0', 'antw 1000 0 0 0 0', 'antw -1 0 0 0 0']) assert.equal(await stuur(s), 400, s);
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
const cellen = [...html.matchAll(/<tr><th scope="row">(.*?)<\/th><td>([^<]*)<\/td><td>([^<]*)<\/td><td>([^<]*)<\/td><\/tr>/g)].map(m => m.slice(1));
assert.equal(status, 200);
const antw = [...html.matchAll(/<tr><th scope="row">([^<]*)<\/th>((?:<td>[^<]*(?:<br>[^<]*)?<\/td>){5})<\/tr>/g)].map(x => x[2].match(/[^<>]+(?=<)/g).filter(y => !/^\/?(td|br)$/.test(y)));
assert.deepEqual(antw, [['15', '8', '53%', '83%', '33%', '6'], ['15', '8', '53%', '83%', '33%', '6']]);
assert.deepEqual(cellen.map(c => c.slice(1)), [['1', '1', '1,236'], ['1', '1', '2'], ['0', '0', '0'], ['0', '0', '1,234']]);
assert.ok(cellen[0][0].startsWith('Total since') && cellen[1][0] === 'Today');
db.exec('DELETE FROM tellers; DELETE FROM antwoorden');
assert.equal((await pagina('?code=geheim'))[0], 200);
// opmerkingen: bewaard met de vraag en beide antwoorden, één keer per nummer; de beslissing alleen voor wie het nummer kent
const nr = '0123456789abcdef'.repeat(2), nr2 = 'f'.repeat(32), op = { i: nr, h: 'Most negyed hat van.', m: 'gapt', v: 'Most … van. (5.15)', z: 'Het is nu kwart over vijf.', a: 'öt óra tizenöt', t: 'negyed hat', s: 0, x: "Ook juist? '); DROP TABLE tellers; --", l: 'nl', n: 4 };
const opm = (o, opties = {}) => stuur(JSON.stringify(o), { pad: '/opm', ...opties });
assert.equal(await opm(op), 204);
assert.equal(await opm({ ...op, x: 'nog eens' }), 204);
const { besluit, uitleg, beslist, dag, ...rest } = db.prepare('SELECT * FROM opmerkingen').get();
assert.deepEqual({ ...rest }, op);
assert.equal(db.prepare('SELECT COUNT(*) AS n FROM opmerkingen').get().n, 1);
assert.equal(await opm({ ...op, i: nr2, s: 2, a: '', x: '' }), 204);
for (const fout of [{ i: 'kort' }, { l: 'xx' }, { n: -1 }, { s: 6 }, { x: '' }, { a: '' }, { s: 5, x: ' ' }, { x: 'x'.repeat(401) }, { v: 5 }, { t: '' }]) assert.equal(await opm({ ...op, i: 'a'.repeat(32), ...fout }), 400, JSON.stringify(fout));
assert.equal(await opm({ ...op, i: 'b'.repeat(32), h: 'я'.repeat(200), v: 'я'.repeat(200), z: 'я'.repeat(200), a: 'я'.repeat(80), t: 'я'.repeat(80), x: 'я'.repeat(400) }), 204);
assert.equal(await stuur('geen json', { pad: '/opm' }), 400);
assert.equal(await stuur('null', { pad: '/opm' }), 400);
assert.equal(await stuur('x'.repeat(5001), { pad: '/opm' }), 413);
assert.equal(await opm(op, { origin: 'https://example.com' }), 403);
vrij = false;
assert.equal(await opm(op), 429);
vrij = true;
const haal = async l => { const r = await worker.fetch(new Request('https://toldi.example/besl', { method: 'POST', headers: { Origin: site }, body: JSON.stringify(l) }), env); return r.status === 200 ? r.json() : r.status; };
assert.deepEqual(await haal([nr, nr2]), []);
db.prepare("UPDATE opmerkingen SET besluit = 1, uitleg = 'Ook juist.', beslist = date('now') WHERE i = ?").run(nr);
assert.deepEqual(await haal([nr, nr2]), [[nr, 1, 'Ook juist.']]);
assert.deepEqual(await haal([nr2]), []);
for (const l of [[], ['x'], {}, Array(11).fill(nr)]) assert.equal(await haal(l), 400);
db.prepare("UPDATE opmerkingen SET beslist = date('now', '-91 day') WHERE i = ?").run(nr);
assert.equal(await opm({ ...op, i: 'c'.repeat(32) }), 204);
assert.deepEqual(await haal([nr]), []);
const vul = db.prepare("INSERT INTO opmerkingen (i, dag, h, m, v, z, a, t, s, x, l, n) SELECT ?, dag, h, m, v, z, a, t, s, x, l, n FROM opmerkingen LIMIT 1");
for (let i = 0; i < 200; i++) vul.run(String(i));
assert.equal(await opm({ ...op, i: 'd'.repeat(32) }), 429);
console.log('Dienst in orde');
