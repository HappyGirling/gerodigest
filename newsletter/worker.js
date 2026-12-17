// GeroDigest newsletter Worker: double opt-in subscribe, confirm, unsubscribe, daily send.
// Bindings (set in wrangler.toml / dashboard): SUBS (KV namespace), EMAIL (send_email, remote).
// Variables: SITE (https://gerodigest.org), API (https://news.gerodigest.org), FROM (digest@gerodigest.org).
const SEND_PER_RUN = 700;           // stay below the subrequest limit of one invocation
const EMAIL_RE = /^[^\s@]{1,64}@[^\s@]{1,255}\.[^\s@]{2,}$/;

const cors = env => ({ 'Access-Control-Allow-Origin': env.SITE, 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type' });
const json = (env, o, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { 'Content-Type': 'application/json', ...cors(env) } });
const page = (title, body) => new Response(`<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>${title}</title><body style="font:16px/1.5 system-ui;max-width:480px;margin:15vh auto;padding:0 20px;text-align:center"><h2>${title}</h2><p>${body}</p><p><a href="https://gerodigest.org">← GeroDigest</a></p>`, { headers: { 'Content-Type': 'text/html;charset=utf-8' } });
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const token = () => [...crypto.getRandomValues(new Uint8Array(24))].map(b => b.toString(16).padStart(2, '0')).join('');

async function subscribe(req, env) {
  let d; try { d = await req.json(); } catch { return json(env, { ok: false, error: 'bad request' }, 400); }
  if (d.website) return json(env, { ok: true });                  // honeypot
  const email = String(d.email || '').trim().toLowerCase();
  if (!EMAIL_RE.test(email) || email.length > 254) return json(env, { ok: false, error: 'Please enter a valid email address.' }, 400);
  const key = 'sub:' + email;
  const cur = await env.SUBS.get(key, 'json');
  if (cur && cur.status === 'active') return json(env, { ok: true, already: true });
  if (cur && cur.status === 'pending' && Date.now() - cur.sent < 10 * 60 * 1000) return json(env, { ok: true });  // 10-min cooldown
  const t = cur ? cur.token : token();
  await env.SUBS.put(key, JSON.stringify({ status: 'pending', token: t, created: cur ? cur.created : Date.now(), sent: Date.now() }));
  await env.SUBS.put('tok:' + t, email);
  const link = `${env.API}/confirm?t=${t}`;
  await env.EMAIL.send({
    to: email, from: env.FROM, subject: 'Confirm your GeroDigest subscription',
    text: `Please confirm your free daily GeroDigest subscription:\n${link}\n\nIf you did not ask for this, just ignore this email.`,
    html: `<p>Please confirm your free daily GeroDigest subscription:</p><p><a href="${link}" style="background:#2a6df4;color:#fff;padding:10px 18px;border-radius:8px;text-decoration:none">Confirm subscription</a></p><p style="color:#777;font-size:13px">If you did not ask for this, just ignore this email.</p>`,
  });
  return json(env, { ok: true });
}

async function confirm(url, env) {
  const email = await env.SUBS.get('tok:' + (url.searchParams.get('t') || ''));
  if (!email) return page('Link not valid', 'This link is invalid or has expired.');
  const rec = await env.SUBS.get('sub:' + email, 'json');
  if (!rec) return page('Link not valid', 'This link is invalid or has expired.');
  await env.SUBS.put('sub:' + email, JSON.stringify({ ...rec, status: 'active', confirmed: Date.now() }));
  return page('You are subscribed ✓', 'You will get one short email a day with the newest ageing-biology papers. Every email has an unsubscribe link.');
}

async function unsubscribe(url, env) {
  const t = url.searchParams.get('t') || '';
  const email = await env.SUBS.get('tok:' + t);
  if (email) { await env.SUBS.delete('sub:' + email); await env.SUBS.delete('tok:' + t); }
  return page('Unsubscribed', 'You will not receive any more emails from GeroDigest.');
}

function buildEmail(latest, link, env) {
  const items = latest.items;
  const rows = items.map(a => `<tr><td style="padding:12px 0;border-top:1px solid #e6e8ee"><a href="${esc(a.url)}" style="color:#1a3fa8;font-weight:600;text-decoration:none">${esc(a.title)}</a><br><span style="color:#333">${esc(a.result)}</span><br><span style="color:#888;font-size:12px">${esc(a.journal)}${a.authors ? ' · ' + esc(a.authors) : ''}</span></td></tr>`).join('');
  const html = `<div style="font:15px/1.5 system-ui,Arial;max-width:620px;margin:0 auto;color:#111"><h2 style="margin:0 0 4px">GeroDigest — ${esc(latest.date)}</h2><p style="color:#666;margin:0 0 12px">${latest.total} new ageing-biology papers; top ${items.length} by importance.</p><table width="100%" cellspacing="0" cellpadding="0">${rows}</table><p style="margin-top:18px"><a href="${env.SITE}">Search the full database</a></p><p style="color:#999;font-size:12px">Automated digest: one-sentence results are machine-written from abstracts and may contain errors — check the paper. <a href="${link}">Unsubscribe</a></p></div>`;
  const text = `GeroDigest — ${latest.date}\n${latest.total} new papers; top ${items.length}:\n\n` + items.map(a => `${a.title}\n${a.result}\n${a.journal}\n${a.url}\n`).join('\n') + `\nFull database: ${env.SITE}\nUnsubscribe: ${link}\n`;
  return { html, text };
}

async function sendDaily(env) {
  const r = await fetch(env.SITE + '/data/latest.json', { cf: { cacheTtl: 0 } });
  if (!r.ok) return 'latest.json not available';
  const latest = await r.json();
  if (!latest.items || !latest.items.length) return 'nothing new';
  const state = (await env.SUBS.get('send:' + latest.date, 'json')) || { cursor: null, sent: 0, done: false };
  if (state.done) return 'already sent for ' + latest.date;
  const list = await env.SUBS.list({ prefix: 'sub:', cursor: state.cursor || undefined, limit: SEND_PER_RUN });
  for (const k of list.keys) {
    const rec = await env.SUBS.get(k.name, 'json');
    if (!rec || rec.status !== 'active') continue;
    const email = k.name.slice(4);
    const { html, text } = buildEmail(latest, `${env.API}/unsubscribe?t=${rec.token}`, env);
    try { await env.EMAIL.send({ to: email, from: env.FROM, subject: `GeroDigest ${latest.date}: ${latest.total} new ageing papers`, html, text }); state.sent++; }
    catch (e) { console.log('send failed', email, String(e).slice(0, 120)); }
  }
  state.cursor = list.list_complete ? null : list.cursor;
  state.done = list.list_complete;
  await env.SUBS.put('send:' + latest.date, JSON.stringify(state), { expirationTtl: 86400 * 14 });
  return `sent ${state.sent} (${state.done ? 'complete' : 'more next run'})`;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors(env) });
    if (url.pathname === '/subscribe' && req.method === 'POST') return subscribe(req, env);
    if (url.pathname === '/confirm') return confirm(url, env);
    if (url.pathname === '/unsubscribe') return unsubscribe(url, env);
    return new Response('GeroDigest newsletter', { status: 200 });
  },
  async scheduled(_e, env, ctx) { ctx.waitUntil(sendDaily(env).then(m => console.log(m))); },
};
