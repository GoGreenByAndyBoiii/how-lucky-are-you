import { parseR, esc } from './_shared.js';
export const config = { runtime: 'edge' };

// Serves the normal site, but with link-preview tags that show this person's result.
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

export default async function handler(req) {
  const u = new URL(req.url), r = u.searchParams.get('r') || '', l = u.searchParams.get('l') === 'da' ? 'da' : 'en', d = parseR(r, l);
  const res = await fetch(new URL('/index.html', u.origin));
  let html = await res.text();
  if (d) {
    const da = d.da, img = `${u.origin}/api/og?r=${encodeURIComponent(r)}&l=${l}`, page = `${u.origin}/t/${encodeURIComponent(r)}${l === 'da' ? '?l=da' : ''}`;
    const title = d.born ? (da ? `Født ${d.born}, i dag ${d.top}` : `Born ${d.born}, now ${d.top}`) : (da ? `${cap(d.top)}${d.top.startsWith('top') ? '' : ' af verden'} i fødselslotteriet` : `${cap(d.top)}${d.top.startsWith('top') ? '' : ' of the world'} in the birth lottery`);
    const desc = da ? `En, der bor i ${d.country}, er heldigere end ${d.ppl} mennesker. Hvor landede du? Tager 2 min, gratis, intet login.` : `Someone living in ${d.country} is luckier than ${d.ppl} people. Where did you land? Takes 2 min, free, no sign-up.`;
    const set = (prop, val) => { const re = new RegExp(`(<meta (?:property|name)="${prop}" content=")[^"]*(")`); html = re.test(html) ? html.replace(re, `$1${esc(val)}$2`) : html.replace('</head>', `<meta property="${prop}" content="${esc(val)}">\n</head>`); };
    set('og:title', title); set('og:description', desc); set('og:image', img); set('twitter:image', img); set('og:url', page);
    set('og:image:alt', title); html = html.replace(/<meta name="description" content="[^"]*">/, `<meta name="description" content="${esc(desc)}">`);
  }
  return new Response(html, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'public, max-age=0, s-maxage=86400' } });
}
