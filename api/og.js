import { ImageResponse } from '@vercel/og';
import { parseR } from './_shared.js';
export const config = { runtime: 'edge' };

const h = (type, style, children) => ({ type, props: { style, children } });

export default async function handler(req) {
  const u = new URL(req.url), d = parseR(u.searchParams.get('r'), u.searchParams.get('l'));
  const font = f => fetch(new URL('/fonts/' + f, u.origin)).then(r => r.arrayBuffer());
  const [bs, ws, pm] = await Promise.all([font('big-shoulders-display-latin-900-normal.woff'), font('work-sans-latin-600-normal.woff'), font('ibm-plex-mono-latin-500-normal.woff')]);
  const da = d ? d.da : false, up = s => s.toUpperCase();
  const kicker = da ? 'FØDSELSLOTTERIET' : 'THE BIRTH LOTTERY';
  const lab = d ? (d.born ? (da ? 'MIN REJSE' : 'MY JOURNEY') : (da ? 'MIT LOD' : 'MY TICKET')) + ' · ' + up((da ? 'Bor i ' : 'Living in ') + d.country) : (da ? 'DIT LOD' : 'YOUR TICKET');
  const big = d ? up((d.born ? (da ? 'I dag ' : 'Now ') : '') + d.top) : 'TOP ?%';
  const bornLine = d && d.born ? up((da ? 'Født ' : 'Born ') + d.born + (d.grew ? ' · ' + d.grew : '')) : null;
  const sub = d ? (da ? `Heldigere end ${d.ppl} mennesker` : `Luckier than ${d.ppl} people`) : (da ? 'Drej lotteriet, og test dit eget held' : 'Spin the lottery, then test your own luck');
  const ask = da ? 'HVAD ER DIT LOD?' : 'WHAT’S YOUR TICKET?';
  const quick = da ? '2 MIN · GRATIS · INTET LOGIN' : '2 MIN · FREE · NO SIGN-UP';
  const ticket = h('div', { display: 'flex', flexDirection: 'column', background: '#F3EAD7', color: '#1E1B16', borderRadius: 24, padding: '30px 40px 26px', width: 1040, boxShadow: '0 14px 0 -4px #C8392B' }, [
    h('div', { fontFamily: 'PM', fontSize: 24, color: '#6B6253' }, lab),
    ...(bornLine ? [h('div', { fontFamily: 'BS', fontSize: Math.min(52, Math.floor(960 / (bornLine.length * 0.44))), color: '#6B6253', marginTop: 10 }, bornLine)] : []),
    h('div', { fontFamily: 'BS', fontSize: Math.min(bornLine ? 128 : 160, Math.floor(960 / (big.length * 0.46))), lineHeight: 1, marginTop: bornLine ? 2 : 12 }, big),
    h('div', { fontFamily: 'WS', fontSize: 32, marginTop: 12 }, sub)
  ]);
  return new ImageResponse(
    h('div', { width: 1200, height: 630, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', alignItems: 'center', background: '#0F1B36', color: '#F3EAD7', padding: '44px 80px 40px' }, [
      h('div', { display: 'flex', width: 1040, justifyContent: 'space-between', alignItems: 'center' }, [
        h('div', { fontFamily: 'BS', fontSize: 44 }, 'HOW LUCKY ARE YOU?'),
        h('div', { fontFamily: 'PM', fontSize: 24, color: '#E9B949' }, kicker)
      ]),
      ticket,
      h('div', { display: 'flex', width: 1040, justifyContent: 'space-between', alignItems: 'center' }, [
        h('div', { display: 'flex', flexDirection: 'column' }, [h('div', { fontFamily: 'BS', fontSize: 50 }, ask), h('div', { fontFamily: 'PM', fontSize: 22, color: '#B9C1DA', marginTop: 2 }, quick)]),
        h('div', { fontFamily: 'WS', fontSize: 30, color: '#E9B949' }, 'howluckyareyou.org')
      ])
    ]),
    { width: 1200, height: 630, fonts: [{ name: 'BS', data: bs, weight: 900 }, { name: 'WS', data: ws, weight: 600 }, { name: 'PM', data: pm, weight: 500 }],
      headers: { 'Cache-Control': 'public, max-age=86400, s-maxage=31536000, immutable' } }
  );
}
