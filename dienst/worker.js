/* Dagtellers van Toldi op Cloudflare. Bewaart alleen aantallen per dag: geen naam, nummer, IP-adres of toestel.
   /cijfers?code=… toont de aantallen; de code staat alleen in de databank, in de tabel instelling. */
const SITE = 'https://marcborghers-bit.github.io', SOORTEN = ['web', 'app', 'beurt'];
/* 'antw' met vijf aantallen: vragen, juist, waarvan woorden, waarvan woorden juist, hints. De app stuurt dit één keer per oefening. */
const ANTW = /^antw (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3})$/;
const vandaag = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Brussels' }).format(new Date());
const terug = (dag, n) => new Date(Date.parse(dag) - n * 864e5).toISOString().slice(0, 10);

async function cijfers(env, code) {
  const kop = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex' };
  const juist = await env.DB.prepare("SELECT v FROM instelling WHERE k = 'cijfers'").first('v');
  if (!code || code !== juist) return new Response('Deze link klopt niet.', { status: 403, headers: { ...kop, 'Content-Type': 'text/plain; charset=utf-8' } });
  const dag = vandaag(), kolommen = ['nieuw_browser', 'nieuw_app', 'oefenbeurten'];
  const per = Object.fromEntries((await env.DB.prepare('SELECT * FROM overzicht WHERE dag > ?').bind(terug(dag, 60)).all()).results.map(r => [r.dag, r]));
  const som = await env.DB.prepare('SELECT MIN(dag) AS dag, SUM(nieuw_browser) AS nieuw_browser, SUM(nieuw_app) AS nieuw_app, SUM(oefenbeurten) AS oefenbeurten FROM overzicht').first();
  const datum = (d, o) => new Date(d).toLocaleDateString('nl-BE', { timeZone: 'UTC', day: 'numeric', month: 'short', ...o });
  const rij = (naam, r) => `<tr><th scope="row">${naam}</th>${kolommen.map(k => `<td>${(r?.[k] ?? 0).toLocaleString('nl-BE')}</td>`).join('')}</tr>`;
  let rijen = '';
  for (let i = 0; i < 60 && terug(dag, i) >= (som.dag ?? dag); i++) rijen += rij(i ? datum(terug(dag, i), { weekday: 'short' }) : 'Vandaag', per[terug(dag, i)]);
  const antw = Object.fromEntries((await env.DB.prepare('SELECT * FROM antwoorden WHERE dag > ?').bind(terug(dag, 60)).all()).results.map(r => [r.dag, r]));
  const asom = await env.DB.prepare('SELECT MIN(dag) AS dag, SUM(vragen) AS vragen, SUM(juist) AS juist, SUM(woorden) AS woorden, SUM(woorden_juist) AS woorden_juist, SUM(hints) AS hints FROM antwoorden').first();
  const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : '–';
  const arij = (naam, r) => `<tr><th scope="row">${naam}</th>${[(r?.vragen ?? 0).toLocaleString('nl-BE'), (r?.juist ?? 0).toLocaleString('nl-BE') + '<br>' + pct(r?.juist, r?.vragen), pct(r?.woorden_juist, r?.woorden), pct(r?.juist - r?.woorden_juist, r?.vragen - r?.woorden), (r?.hints ?? 0).toLocaleString('nl-BE')].map(x => `<td>${x}</td>`).join('')}</tr>`;
  let arijen = '';
  for (let i = 0; i < 60 && terug(dag, i) >= (asom.dag ?? dag); i++) arijen += arij(i ? datum(terug(dag, i), { weekday: 'short' }) : 'Vandaag', antw[terug(dag, i)]);
  return new Response(`<!DOCTYPE html><html lang="nl-BE"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Cijfers van Toldi</title>
<style>:root{color-scheme:light dark}body{font:17px/1.5 system-ui,sans-serif;max-width:640px;margin:auto;padding:16px;background:light-dark(#fff,#12201a);color:light-dark(#1a2620,#eef5f0)}h1{font-size:26px;line-height:1.2;margin:8px 0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:8px 4px;text-align:right;border-bottom:1px solid light-dark(#c9d8ce,#3a5647)}th:first-child{text-align:left}thead th{vertical-align:bottom;line-height:1.2}tbody th{font-weight:400}tbody tr:first-child>*{font-weight:700;background:light-dark(#eaf3ed,#1e372b)}ul{padding-left:1.2em}h2{font-size:21px;margin:28px 0 4px}.a{font-size:15px}.a th,.a td{padding-inline:3px}</style>
<h1>Cijfers van Toldi</h1><h2>Gebruik</h2><table><thead><tr><th scope="col">Dag</th><th scope="col">Nieuw in browser</th><th scope="col">Nieuw als app</th><th scope="col">Oefenbeurten</th></tr></thead><tbody>${rij('Totaal' + (som.dag ? ` sinds ${datum(som.dag, { year: 'numeric' })}` : ''), som)}${rijen}</tbody></table>
<ul><li><b>Nieuw in browser:</b> toestellen die Toldi voor het eerst op de website openden.</li><li><b>Nieuw als app:</b> toestellen die Toldi voor het eerst via het icoon openden. Wie eerst de website opende, telt in allebei de kolommen.</li><li><b>Oefenbeurt:</b> er is minstens één oefening gestart. Wie na meer dan een half uur een nieuwe oefening start, begint een nieuwe beurt.</li></ul>
<h2>Antwoorden</h2><table class="a"><thead><tr><th scope="col">Dag</th><th scope="col">Vragen</th><th scope="col">Juist</th><th scope="col">Woor&shy;den</th><th scope="col">Gram&shy;matica</th><th scope="col">Hints</th></tr></thead><tbody>${arij('Totaal' + (asom.dag ? ` sinds ${datum(asom.dag)}` : ''), asom)}${arijen}</tbody></table>
<ul><li><b>Vragen:</b> elke vraag telt één keer per oefening, ook in de niveautest. Een herhaling na een fout telt niet opnieuw.</li><li><b>Juist:</b> aantal en percentage meteen juist, zoals op het scorebord. Een hint of een vergeten accent telt als niet juist.</li><li><b>Woorden en Grammatica:</b> het percentage dat meteen juist is.</li></ul>
<p>Het blijft een schatting. Verwijderen telt niet af, opnieuw installeren telt weer mee en oefenen zonder internet telt niet mee.</p></html>`, { headers: kop });
}

export default {
  async fetch(req, env) {
    const uit = status => new Response(null, { status, headers: { 'Access-Control-Allow-Origin': SITE } });
    const url = new URL(req.url);
    if (req.method === 'GET' && url.pathname === '/cijfers') return cijfers(env, url.searchParams.get('code'));
    if (url.pathname !== '/tel') return uit(404);
    if (req.method !== 'POST') return uit(405);
    if (req.headers.get('Origin') !== SITE) return uit(403);
    if (+req.headers.get('Content-Length') > 30) return uit(413);
    const soort = await req.text();
    const m = ANTW.exec(soort);
    if (!m && !SOORTEN.includes(soort)) return uit(400);
    // houdt één toestel tegen dat blijft sturen, zodat de gratis daglimiet voor alle apps samen overeind blijft; het IP-adres wordt niet bewaard
    if (!(await env.REM.limit({ key: req.headers.get('CF-Connecting-IP') ?? '' })).success) return uit(429);
    if (m) {
      const [v, j, w, wj, h] = m.slice(1).map(Number);
      if (!v || j > v || w > v || wj > w || wj > j || j - wj > v - w || h > v - j) return uit(400);
      await env.DB.prepare('INSERT INTO antwoorden VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (dag) DO UPDATE SET vragen = vragen + excluded.vragen, juist = juist + excluded.juist, woorden = woorden + excluded.woorden, woorden_juist = woorden_juist + excluded.woorden_juist, hints = hints + excluded.hints').bind(vandaag(), v, j, w, wj, h).run();
      return uit(204);
    }
    await env.DB.prepare('INSERT INTO tellers (dag, soort, aantal) VALUES (?, ?, 1) ON CONFLICT (dag, soort) DO UPDATE SET aantal = aantal + 1').bind(vandaag(), soort).run();
    return uit(204);
  },
};
