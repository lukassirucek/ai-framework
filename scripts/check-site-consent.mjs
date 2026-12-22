#!/usr/bin/env node
/* Checks that the live site's analytics respect Consent Mode.
 *
 * Opens the site in headless Chrome with a throwaway profile and records what it
 * sends to Google, per scenario: no choice, stored "denied", stored "granted",
 * and "granted" then Decline via Cookie settings. Analytics hits are answered
 * locally with 204, so nothing reaches GA. Needs Google Chrome and Node 22+.
 *
 *   node scripts/check-site-consent.mjs URL       (the site to check, e.g. https://www.example.com/)
 *
 * Exit 0 = all expectations met, 1 = a check failed, 2 = could not run.
 */
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const URL_ = process.argv[2];
if (!URL_) { console.error('usage: node scripts/check-site-consent.mjs URL'); process.exit(2); }
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const profile = mkdtempSync(join(tmpdir(), 'consent-'));
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', '--no-first-run',
  `--user-data-dir=${profile}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });

async function endpoint() {
  let err = '';
  return new Promise((ok, no) => {
    const t = setTimeout(() => no(new Error('Chrome did not start: ' + err.slice(-400))), 20000);
    chrome.stderr.on('data', d => {
      err += d;
      const m = err.match(/DevTools listening on (ws:\S+)/);
      if (m) { clearTimeout(t); ok(m[1]); }
    });
    chrome.on('exit', c => { clearTimeout(t); no(new Error('Chrome exited ' + c + ': ' + err.slice(-400))); });
  });
}

let failed = false;
function check(ok, text) { if (!ok) { failed = true; } console.log(`  ${ok ? 'ok  ' : 'FAIL'} ${text}`); }

async function main() {
  const ws = new WebSocket(await endpoint());
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0; const pending = new Map(); const handlers = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id) {
      const p = pending.get(m.id); pending.delete(m.id);
      if (m.error) { p.no(new Error(m.error.message)); } else { p.ok(m.result); }
    } else if (handlers.has(m.sessionId)) { handlers.get(m.sessionId)(m); }
  };
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => {
    pending.set(++id, { ok, no }); ws.send(JSON.stringify({ id, method, params, sessionId }));
  });

  async function scenario(name, stored, after) {
    console.log(`\n${name}`);
    const { browserContextId } = await send('Target.createBrowserContext');
    const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    const hits = [], hosts = new Set();
    handlers.set(sessionId, m => {
      if (m.method === 'Network.requestWillBeSent') { try { hosts.add(new URL(m.params.request.url).host); } catch { /* data: */ } }
      if (m.method === 'Fetch.requestPaused') {
        const q = new URL(m.params.request.url).searchParams;
        hits.push({ gcs: q.get('gcs'), pscdl: q.get('pscdl'), em: q.get('em'), ep: q.get('en'), cid: q.get('cid'),
          body: (m.params.request.postData || '').slice(0, 200), host: new URL(m.params.request.url).host });
        send('Fetch.fulfillRequest', { requestId: m.params.requestId, responseCode: 204,
          responseHeaders: [{ name: 'Access-Control-Allow-Origin', value: '*' }] }, sessionId).catch(() => {});
      }
    });
    const s = (method, p) => send(method, p, sessionId);
    await s('Network.enable'); await s('Page.enable'); await s('Runtime.enable');
    await s('Fetch.enable', { patterns: ['*collect?*', '*doubleclick.net/*', '*google.com/ccm/*', '*google.com/ads/*', '*google.com/pagead/*'].map(urlPattern => ({ urlPattern })) });
    if (stored) { await s('Network.setCookie', { name: 'ls_consent', value: stored, url: URL_, secure: true }); }
    await s('Page.navigate', { url: URL_ });
    await sleep(9000);
    const js = async e => (await s('Runtime.evaluate', { expression: e, returnByValue: true })).result.value;
    const state = async () => ({
      cookies: (await s('Network.getCookies', {})).cookies.map(c => c.name),
      banner: await js('!!document.querySelector(".ls-consent")'),
    });
    const before = { hits: hits.slice(), ...(await state()) };
    let later = null;
    if (after) {
      await js(after);
      await sleep(3000);
      later = { hits: hits.slice(before.hits.length), ...(await state()) };
    }
    console.log('  hits:', JSON.stringify(before.hits.map(h => [h.host, h.ep || h.body, h.gcs, h.em ? 'em=' + h.em : ''])));
    console.log('  cookies:', before.cookies.join(', ') || '(none)', '| hosts:', [...hosts].join(', '));
    await send('Target.disposeBrowserContext', { browserContextId });
    handlers.delete(sessionId);
    return { before, later, hosts };
  }

  const ga = c => c.filter(n => n.startsWith('_g'));
  const google = hits => hits.length && hits.every(h => h.gcs);

  for (const [name, stored] of [['No choice yet', null], ['Stored Decline', 'denied']]) {
    const { before } = await scenario(name, stored);
    check(before.banner === (stored === null), stored ? 'banner hidden' : 'banner shown');
    check(ga(before.cookies).length === 0, 'no Google cookies');
    check(google(before.hits) && before.hits.every(h => h.gcs === 'G100'), 'all hits are cookieless pings (gcs=G100)');
    check(before.hits.every(h => !h.em), 'no user-provided data (em)');
  }
  const { before, later } = await scenario('Stored Allow, then Decline', 'granted',
    'document.querySelector(".ls-cookie-settings").click(); document.querySelector(".ls-consent-decline").click();');
  check(ga(before.cookies).length > 0, 'GA cookies set after Allow');
  check(google(before.hits) && before.hits.every(h => h.gcs === 'G101'), 'analytics granted, ads still denied (gcs=G101)');
  check(before.hits.every(h => !h.em), 'no user-provided data (em)');
  check(ga(later.cookies).length === 0, 'GA cookies removed by Decline: ' + (ga(later.cookies).join(', ') || 'none left'));
  check(later.hits.every(h => h.gcs === 'G100'), `hits after Decline are gcs=G100 (${later.hits.length} seen)`);
  ws.close();
}

main().catch(e => { console.error(String(e.message || e)); process.exitCode = 2; }).finally(async () => {
  chrome.kill(); await sleep(800);
  rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 });
  if (failed && !process.exitCode) { process.exitCode = 1; }
});
