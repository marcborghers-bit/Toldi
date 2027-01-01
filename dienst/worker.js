/* Dagtellers van Toldi op Cloudflare. Bewaart alleen aantallen per dag: geen naam, nummer, IP-adres of toestel.
   /cijfers?code=… toont de aantallen; de code staat alleen in de databank, in de tabel instelling. De pagina ververst zichzelf elke minuut, maar niet op de achtergrond: elk verzoek telt mee voor de gratis daglimiet. */
const SITE = 'https://marcborghers-bit.github.io', SOORTEN = ['web', 'app', 'beurt'];
/* poll over een betaalde, grotere Toldi: 'poll ja nl', met ja, nee of later ('niet nu'), in de tabel tellers; Servisch telt als één taal. 'poll ja nl -fr': wie eerst 'niet nu' koos in het Frans, antwoordt nu ja in het Nederlands; die 'niet nu' gaat er weer af */
const TALEN = { nl: 'Dutch', fr: 'French', en: 'English', de: 'German', ru: 'Russian', sr: 'Serbian' }, POLL = /^(poll (?:ja|nee|later) (?:nl|fr|en|de|ru|sr))(?: -(nl|fr|en|de|ru|sr))?$/;
/* 'speler nl 2': een toestel oefent vandaag voor het eerst, in het Nederlands; 2: ook voor het eerst deze maand, 3: voor het eerst ooit. Het toestel houdt dat zelf bij. Eigen tabel, met periode '2027-01-01', '2027-01' of 'ooit', zodat de cijferpagina weinig rijen leest. */
const SPELER = /^speler (nl|fr|en|de|ru|sr) ([123])$/;
/* 'antw' met vijf aantallen: vragen, juist, waarvan woorden, waarvan woorden juist, 'weet ik niet' (kolom hints). De app stuurt dit één keer per oefening. */
const ANTW = /^antw (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3}) (\d{1,3})$/;
const vandaag = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Brussels' }).format(new Date());
const terug = (dag, n) => new Date(Date.parse(dag) - n * 864e5).toISOString().slice(0, 10);

async function cijfers(env, code) {
  const kop = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex' };
  const juist = await env.DB.prepare("SELECT v FROM instelling WHERE k = 'cijfers'").first('v');
  if (!code || code !== juist) return new Response('This link is not valid.', { status: 403, headers: { ...kop, 'Content-Type': 'text/plain; charset=utf-8' } });
  const dag = vandaag(), kolommen = ['nieuw_browser', 'nieuw_app', 'oefenbeurten', 'spelers'];
  const spelers = {};
  for (const r of (await env.DB.prepare("SELECT * FROM spelers WHERE periode > ?1 UNION ALL SELECT * FROM spelers WHERE periode IN (?2, 'ooit')").bind(terug(dag, 60), dag.slice(0, 7)).all()).results) (spelers[r.periode] ??= {})[r.taal] = r.aantal;
  const aantal = (periode, l = Object.keys(TALEN)) => l.reduce((n, x) => n + (spelers[periode]?.[x] ?? 0), 0);
  const per = Object.fromEntries((await env.DB.prepare('SELECT * FROM overzicht WHERE dag > ?').bind(terug(dag, 60)).all()).results.map(r => [r.dag, r]));
  const som = await env.DB.prepare('SELECT MIN(dag) AS dag, SUM(nieuw_browser) AS nieuw_browser, SUM(nieuw_app) AS nieuw_app, SUM(oefenbeurten) AS oefenbeurten FROM overzicht').first();
  const datum = (d, o) => new Date(d).toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', ...o });
  const rij = (naam, r) => `<tr><th scope="row">${naam}</th>${kolommen.map(k => `<td>${k === 'spelers' && !r?.[k] ? '–' : (r?.[k] ?? 0).toLocaleString('en-GB')}</td>`).join('')}</tr>`;
  const srij = (naam, l) => `<tr><th scope="row">${naam}</th>${[dag, dag.slice(0, 7), 'ooit'].map(p => `<td>${aantal(p, l).toLocaleString('en-GB')}</td>`).join('')}<td>${aantal('ooit') ? Math.round(100 * aantal('ooit', l) / aantal('ooit')) + '%' : '–'}</td></tr>`;
  let rijen = '';
  for (let i = 0; i < 60 && terug(dag, i) >= (som.dag ?? dag); i++) rijen += rij(i ? datum(terug(dag, i), { weekday: 'short' }) : 'Today', { ...per[terug(dag, i)], spelers: aantal(terug(dag, i)) });
  const antw = Object.fromEntries((await env.DB.prepare('SELECT * FROM antwoorden WHERE dag > ?').bind(terug(dag, 60)).all()).results.map(r => [r.dag, r]));
  const asom = await env.DB.prepare('SELECT MIN(dag) AS dag, SUM(vragen) AS vragen, SUM(juist) AS juist, SUM(woorden) AS woorden, SUM(woorden_juist) AS woorden_juist, SUM(hints) AS hints FROM antwoorden').first();
  const pct = (a, b) => b ? Math.round(100 * a / b) + '%' : '–';
  const arij = (naam, r) => `<tr><th scope="row">${naam}</th>${[(r?.vragen ?? 0).toLocaleString('en-GB'), (r?.juist ?? 0).toLocaleString('en-GB') + '<br>' + pct(r?.juist, r?.vragen), pct(r?.woorden_juist, r?.woorden), pct(r?.juist - r?.woorden_juist, r?.vragen - r?.woorden), (r?.hints ?? 0).toLocaleString('en-GB')].map(x => `<td>${x}</td>`).join('')}</tr>`;
  let arijen = '';
  for (let i = 0; i < 60 && terug(dag, i) >= (asom.dag ?? dag); i++) arijen += arij(i ? datum(terug(dag, i), { weekday: 'short' }) : 'Today', antw[terug(dag, i)]);
  const poll = Object.fromEntries((await env.DB.prepare("SELECT soort, SUM(aantal) AS n FROM tellers WHERE soort LIKE 'poll %' GROUP BY soort").all()).results.map(r => [r.soort, r.n]));
  const stem = (a, l) => l.reduce((n, x) => n + (poll[`poll ${a} ${x}`] ?? 0), 0);
  const prij = (naam, l) => { const ja = stem('ja', l), nee = stem('nee', l), later = stem('later', l); return `<tr><th scope="row">${naam}</th>${[ja, nee, later, ja + nee + later].map(n => `<td>${n.toLocaleString('en-GB')}</td>`).join('')}<td>${pct(ja, ja + nee)}</td></tr>`; };
  return new Response(`<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Toldi statistics</title>
<style>:root{color-scheme:light dark}body{font:17px/1.5 system-ui,sans-serif;max-width:640px;margin:auto;padding:16px;background:light-dark(#fff,#12201a);color:light-dark(#1a2620,#eef5f0)}h1{font-size:26px;line-height:1.2;margin:8px 0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:8px 4px;text-align:right;border-bottom:1px solid light-dark(#c9d8ce,#3a5647)}th:first-child{text-align:left}thead th{vertical-align:bottom;line-height:1.2}tbody th{font-weight:400}tbody tr:first-child>*{font-weight:700;background:light-dark(#eaf3ed,#1e372b)}ul{padding-left:1.2em}h2{font-size:21px;margin:28px 0 4px}.a{font-size:15px}.a th,.a td{padding-inline:3px}</style>
<script>{let t=Date.now();const ververs=async()=>{if(document.hidden||Date.now()-t<59e3)return;t=Date.now();try{const r=await fetch(location.href,{cache:'no-store'});if(r.ok)document.body.innerHTML=new DOMParser().parseFromString(await r.text(),'text/html').body.innerHTML}catch{}};setInterval(ververs,6e4);document.addEventListener('visibilitychange',ververs)}</script>
<h1>Toldi statistics</h1><p>Updated at ${new Date().toLocaleTimeString('en-GB', { timeZone: 'Europe/Brussels', hour: '2-digit', minute: '2-digit' })}. This page refreshes every minute while it is open on your screen.</p><h2>Usage</h2><table class="a"><thead><tr><th scope="col">Day</th><th scope="col">New in browser</th><th scope="col">New as app</th><th scope="col">Practice sessions</th><th scope="col">Players</th></tr></thead><tbody>${rij('Total' + (som.dag ? ` since ${datum(som.dag, { year: 'numeric' })}` : ''), { ...som, spelers: aantal('ooit') })}${rijen}</tbody></table>
<ul><li><b>New in browser:</b> devices that opened Toldi on the website for the first time.</li><li><b>New as app:</b> devices that opened Toldi from its icon for the first time. A device that opened the website first can count in both columns.</li><li><b>Practice session:</b> at least one exercise was started. Starting an exercise more than half an hour after the previous one begins a new session.</li><li><b>Players:</b> different devices that started at least one exercise that day, counted since 1 January 2027. The total counts each device once, so it is lower than the days added up.</li></ul>
<h2>Players by language</h2><table class="a"><thead><tr><th scope="col">Language</th><th scope="col">Today</th><th scope="col">This month</th><th scope="col">Since 1 Jan 2027</th><th scope="col">Share</th></tr></thead><tbody>${srij('All languages')}${Object.entries(TALEN).map(([k, n]) => srij(n, [k])).join('')}</tbody></table>
<ul><li>Each column counts a device once, in the language it used for its first exercise of that period. Someone who plays on two devices counts twice. No names or device numbers are stored.</li><li><b>Share:</b> of all players since 1 January 2027.</li></ul>
<h2>Answers</h2><table class="a"><thead><tr><th scope="col">Day</th><th scope="col">Ques&shy;tions</th><th scope="col">Correct</th><th scope="col">Words</th><th scope="col">Gram&shy;mar</th><th scope="col">Don’t know</th></tr></thead><tbody>${arij('Total' + (asom.dag ? ` since ${datum(asom.dag)}` : ''), asom)}${arijen}</tbody></table>
<ul><li><b>Questions:</b> each question counts once per exercise, including in the placement test. A repeat after a mistake does not count again.</li><li><b>Correct:</b> number and percentage right first time, as on the scoreboard. A missing accent counts as not correct; an answer after a hint can be correct.</li><li><b>Words and Grammar:</b> the percentage right first time.</li><li><b>Don’t know:</b> questions given up without an answer. Hints are not counted.</li></ul>
<h2>Poll: €5 a month for a bigger Toldi?</h2><table class="a"><thead><tr><th scope="col">Language</th><th scope="col">Yes</th><th scope="col">No</th><th scope="col">Not now</th><th scope="col">Total</th><th scope="col">% yes</th></tr></thead><tbody>${prij('All languages', Object.keys(TALEN))}${Object.entries(TALEN).map(([k, n]) => prij(n, [k])).join('')}</tbody></table>
<ul><li>Shown after practising on at least three days, and it stays until Yes, No or Not now is pressed. Someone who chose “Not now” can still answer in the settings; their “Not now” is then replaced by the answer.</li><li><b>% yes:</b> the share of yes among yes and no; “Not now” is left out. “Not now” has been counted since version 47, on 1 January 2027.</li></ul>
<p>These figures are estimates. Removing the app does not lower the count, and reinstalling it counts again. Practice sessions started offline are not counted; answers given offline are sent later.</p></html>`, { headers: kop });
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
    const p = POLL.exec(soort), s = SPELER.exec(soort);
    if (!m && !p && !s && !SOORTEN.includes(soort) || p?.[2] && p[1].startsWith('poll later')) return uit(400);
    // houdt één toestel tegen dat blijft sturen, zodat de gratis daglimiet voor alle apps samen overeind blijft; het IP-adres wordt niet bewaard
    if (!(await env.REM.limit({ key: req.headers.get('CF-Connecting-IP') ?? '' })).success) return uit(429);
    if (m) {
      const [v, j, w, wj, h] = m.slice(1).map(Number);
      if (!v || j > v || w > v || wj > w || wj > j || j - wj > v - w || h > v - j) return uit(400);
      await env.DB.prepare('INSERT INTO antwoorden VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (dag) DO UPDATE SET vragen = vragen + excluded.vragen, juist = juist + excluded.juist, woorden = woorden + excluded.woorden, woorden_juist = woorden_juist + excluded.woorden_juist, hints = hints + excluded.hints').bind(vandaag(), v, j, w, wj, h).run();
      return uit(204);
    }
    if (s) {
      const dag = vandaag(), periodes = [dag, dag.slice(0, 7), 'ooit'].slice(0, +s[2]);
      await env.DB.batch(periodes.map(x => env.DB.prepare('INSERT INTO spelers VALUES (?, ?, 1) ON CONFLICT (periode, taal) DO UPDATE SET aantal = aantal + 1').bind(x, s[1])));
      return uit(204);
    }
    const tel = (s, n) => env.DB.prepare('INSERT INTO tellers (dag, soort, aantal) VALUES (?, ?, ?) ON CONFLICT (dag, soort) DO UPDATE SET aantal = aantal + excluded.aantal').bind(vandaag(), s, n).run();
    await tel(p ? p[1] : soort, 1);
    if (p?.[2]) await tel('poll later ' + p[2], -1);
    return uit(204);
  },
};
