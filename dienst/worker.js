/* Dagtellers van Toldi op Cloudflare. Bewaart alleen een aantal per dag en per soort: geen naam, nummer, IP-adres of toestel. */
const SITE = 'https://marcborghers-bit.github.io', SOORTEN = ['web', 'app', 'beurt'];
const vandaag = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Brussels' }).format(new Date());

export default {
  async fetch(req, env) {
    const uit = status => new Response(null, { status, headers: { 'Access-Control-Allow-Origin': SITE } });
    if (new URL(req.url).pathname !== '/tel') return uit(404);
    if (req.method !== 'POST') return uit(405);
    if (req.headers.get('Origin') !== SITE) return uit(403);
    if (+req.headers.get('Content-Length') > 20) return uit(413);
    const soort = await req.text();
    if (!SOORTEN.includes(soort)) return uit(400);
    await env.DB.prepare('INSERT INTO tellers (dag, soort, aantal) VALUES (?, ?, 1) ON CONFLICT (dag, soort) DO UPDATE SET aantal = aantal + 1').bind(vandaag(), soort).run();
    return uit(204);
  },
};
