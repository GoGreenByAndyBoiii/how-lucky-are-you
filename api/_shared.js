import NAMES from './names.js';
// r = CODE-TOP[-BORN][-GREW], TOP/BORN in tenths of a percent (37 = top 3.7%)
export function parseR(r, l) {
  const p = String(r || '').split('-'), da = l === 'da';
  const name = c => (NAMES[c] ? NAMES[c][da ? 1 : 0] : null);
  if (!NAMES[p[0]] || !/^\d{1,4}$/.test(p[1] || '')) return null;
  // Top half: "top 3.7%". Bottom half: "luckier than 4%" (never "top 96%").
  const fmtP = x => { const s = x < 10 ? x.toFixed(1) : String(Math.round(x)); return da ? s.replace('.', ',') + ' %' : s + '%'; };
  const pct = v => { const x = Math.min(100, Math.max(0.1, Number(v) / 10)); return x <= 50 ? 'top ' + fmtP(x) : (da ? 'heldigere end ' : 'luckier than ') + fmtP(Math.max(0.1, 100 - x)); };
  const born = /^\d{1,4}$/.test(p[2] || '') ? pct(p[2]) : null;
  const ppl = (() => { const n = (1 - Number(p[1]) / 1000) * 8.0437; return n >= 1 ? (da ? n.toFixed(1).replace('.', ',') + ' mia.' : n.toFixed(1) + ' billion') : (da ? Math.round(n * 1000) + ' mio.' : Math.round(n * 1000) + ' million'); })();
  return {code: p[0], country: name(p[0]), top: pct(p[1]), born, grew: p[3] && NAMES[p[3]] ? name(p[3]) : null, ppl, da, up: born ? Number(p[1]) < Number(p[2]) : null};
}
export const esc = s => String(s).replace(/[&<>"']/g, m => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[m]);
