// Cloudflare Pages Function: actuele stand van DC DVSA uit TeamBeheer (Dartsbond Midden Nederland).
// /api/dbmn-stand geeft de stand van divisie 1B als JSON; ?div=... kiest een andere divisie.
// De stand wordt een uur bewaard, zodat TeamBeheer niet bij elk bezoek wordt aangesproken.

const BOND = '41';          // Dartsbond Midden Nederland in TeamBeheer
const STANDAARD_DIV = '1B'; // de divisie van DC DVSA

function seizoen(nu = new Date()) {
  const j = nu.getUTCFullYear() % 100;
  const start = nu.getUTCMonth() >= 7 ? j : j - 1; // nieuw seizoen vanaf augustus
  const tw = (n) => String((n + 100) % 100).padStart(2, '0');
  return tw(start) + '-' + tw(start + 1);
}

function tekst(html) {
  return html.replace(/<[^>]+>/g, '').replace(/&#39;/g, "'").replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/\s+/g, ' ').trim();
}

function leesStand(html) {
  const body = (html.split('<tbody')[1] || '').split('</tbody>')[0];
  const rijen = [];
  for (const tr of body.split(/<tr[^>]*>/).slice(1)) {
    const cellen = [...tr.matchAll(/<td([^>]*)>([\s\S]*?)<\/td>/g)];
    if (cellen.length < 5) continue;
    const kleur = (cellen[0][1].match(/(green|orange|red)/) || [])[1] || '';
    const ronde = cellen.slice(2, cellen.length - 3).map((c) => tekst(c[2]));
    const n = cellen.length;
    rijen.push({
      positie: Number(tekst(cellen[0][2])) || rijen.length + 1,
      team: tekst(cellen[1][2]),
      gespeeld: ronde.filter((x) => /^\d+$/.test(x)).length,
      punten: Number(tekst(cellen[n - 3][2])) || 0,
      gemiddeld: tekst(cellen[n - 2][2]),
      straf: tekst(cellen[n - 1][2]),
      status: { green: 'kampioen', orange: 'nacompetitie', red: 'degradatie' }[kleur] || ''
    });
  }
  return rijen;
}

export async function onRequest({ request }) {
  const binnen = new URL(request.url);
  const div = (binnen.searchParams.get('div') || STANDAARD_DIV).replace(/[^A-Za-z0-9]/g, '').slice(0, 4);
  const s = seizoen();
  const bron = `https://feeds.teambeheer.nl/web/stand/?d=${BOND}&div=${div}&s=${s}`;
  try {
    const antwoord = await fetch(bron, { cf: { cacheTtl: 3600, cacheEverything: true }, headers: { 'User-Agent': 'dvsa.nl' } });
    if (!antwoord.ok) throw new Error('status ' + antwoord.status);
    const stand = leesStand(await antwoord.text());
    if (!stand.length) throw new Error('lege stand');
    return json({ divisie: div, seizoen: s, bron: `https://www.dbmn.nl/competitie/`, bijgewerkt: new Date().toISOString(), stand }, 200, 3600);
  } catch (e) {
    return json({ fout: 'De stand is even niet bereikbaar' }, 502, 60);
  }
}

function json(data, status, maxAge) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=' + maxAge }
  });
}
