// Start the real stack, drive its page with sandboxed Chrome, and record browser failures.
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const readline = require('node:readline');
const path = require('node:path');
const fs = require('node:fs');
const {setTimeout: delay} = require('node:timers/promises');

const ROOT = path.join(__dirname, '..', '..', '..');
const venvPython = path.join(ROOT, '.venv', 'bin', 'python');
const SHOTS = process.env.SPECTATOR_SHOTS;

async function startFixture({runnerCase} = {}) {
  const python = process.env.ENACTIVE_TEST_PYTHON || process.env.PYTHON || (fs.existsSync(venvPython) ? venvPython : 'python3');
  const child = spawn(python, ['-m', 'tests.fixtures.spectator.real_stack', ...(runnerCase ? ['--runner-case', runnerCase] : [])],
    {cwd: ROOT, stdio: ['pipe', 'pipe', 'inherit']});
  const lines = readline.createInterface({input: child.stdout});
  const closed = once(child, 'close');
  const stop = async () => {
    if (child.exitCode === null && child.signalCode === null) child.kill();
    await closed;
  };
  const stopOnExit = () => child.kill();
  process.once('exit', stopOnExit);
  child.once('close', () => process.removeListener('exit', stopOnExit));
  let timer;
  try {
    const line = await Promise.race([
      once(lines, 'line'),
      closed.then(([code, signal]) => { throw new Error(`Fixture exited before readiness (${code ?? signal})`); }),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error('Fixture did not start in 30 seconds')), 30000);
      }),
    ]);
    const {url, control, sessions, hostile} = JSON.parse(line[0]);
    const origin = new URL(url).origin;
    const json = async (route, method = 'GET') => {
      const response = await fetch(route, {method, signal: AbortSignal.timeout(10000)});
      const body = await response.json();
      if (!response.ok) throw new Error(`${method} ${route}: HTTP ${response.status} ${JSON.stringify(body)}`);
      return body;
    };
    const post = route => json(control + '/__ctl/' + route, 'POST');
    return {url, origin, sessions, hostile, stop, get: route => json(origin + route),
      view: (run, route) => json(`${origin}/api/view/run/${sessions[run]}/${route}`),
      state: () => json(control + '/__ctl/state'), viewer: mode => post(`viewer?mode=${mode}`),
      advance: n => post(`advance?n=${n}`), finalize: () => post('finalize'),
      partialInput: () => post('partial_input'),
      amendEviction: seq => post(`amend_eviction?seq=${seq}`),
      pauseMode: mode => post(`pause_mode?mode=${mode}`),
      custodianDown: () => post('custodian?mode=down')};
  } catch (error) {
    await stop().catch(() => {});
    throw error;
  } finally {
    clearTimeout(timer);
    lines.close();
    child.stdout.resume();
  }
}

async function launch(options = {}) {
  return require('puppeteer').launch({headless: true, ...options});
}

/** Track browser failures and production requests, allowing only deliberately induced viewer outages. */
async function open(browser, url, {width = 1440, height = 900, scheme = 'light', mobile = false, expect503 = false,
  strictConsole = false, diagnosticsOut = null, beforeNavigate = null} = {}) {
  const page = await browser.newPage();
  const origin = new URL(url).origin;
  const problems = [];
  // Bounded structured record beside `problems`, for the read-only spectator observer.
  const KEEP = 500;
  const diagnostics = {console_errors: [], page_errors: [], request_failed: [], blocked_mutations: [],
    responses: [], response_total: 0, responses_truncated: 0, allowed_probe_403: null};
  if (diagnosticsOut) {
    diagnosticsOut.diagnostics = diagnostics;
    diagnosticsOut.problems = problems;
  }
  try {
    await page.setViewport({width, height, deviceScaleFactor: 1, isMobile: mobile, hasTouch: mobile});
    await page.emulateMediaFeatures([{name: 'prefers-color-scheme', value: scheme}]);
    await page.evaluateOnNewDocument(() => document.addEventListener('securitypolicyviolation',
      e => console.error(`CSP violation: ${e.violatedDirective} ${e.blockedURI}`)));
    page.problems = problems;
    page.diagnostics = diagnostics;
    page.allowProbePostStatus = false;
    const keep = (list, item) => { if (list.length < KEEP) list.push(item); };
    page.expect503 = expect503;
    if (beforeNavigate) await beforeNavigate(page, origin);
    else page.on('request', request => {
      const target = new URL(request.url());
      if (target.origin !== origin) page.problems.push(`external request: ${request.url()}`);
    });
    // The response listener independently checks HTTP statuses.
    page.on('console', m => {
      if (m.type() !== 'error') return;
      const text = m.text();
      if (strictConsole) {
        const locUrl = m.location()?.url || '';
        const expectedProbe403 = page.allowProbePostStatus && /Failed to load resource:.*403/.test(text)
          && locUrl === `${origin}/api/status`;
        if (expectedProbe403) return;
      } else if (/Failed to load resource/.test(text)) {
        return;
      }
      page.problems.push(`console: ${text}`);
      keep(page.diagnostics.console_errors, text);
    });
    page.on('pageerror', e => { page.problems.push(`pageerror: ${e.message}`); keep(page.diagnostics.page_errors, e.message); });
    page.on('requestfailed', r => {
      page.problems.push(`requestfailed: ${r.url()} ${r.failure()?.errorText}`);
      keep(page.diagnostics.request_failed, {url: r.url(), error: r.failure()?.errorText});
    });
    page.on('response', response => {
      const {pathname} = new URL(response.url());
      const status = response.status();
      const method = response.request().method();
      page.diagnostics.response_total += 1;
      if (page.diagnostics.responses.length < KEEP) page.diagnostics.responses.push({method, pathname, status});
      else page.diagnostics.responses_truncated += 1;
      // Only the one flagged intentional `POST /api/status` probe may answer 403.
      if (status === 403 && method === 'POST' && pathname === '/api/status' && page.allowProbePostStatus) {
        page.diagnostics.allowed_probe_403 = {method, pathname, status};
        return;
      }
      if (status < 400 || (status === 503 && page.expect503 && pathname.startsWith('/api/view/'))
          || (status === 503 && page.expectPause503 && pathname === '/api/pause')
          || (status === 503 && page.expectClosedCustodian && pathname === '/api/status')) return;
      page.problems.push(`http ${status}: ${pathname}`);
    });
    await page.goto(url, {waitUntil: 'load'});
    return page;
  } catch (error) {
    await page.close().catch(() => {});
    throw error;
  }
}

async function shot(page, name) {
  if (!SHOTS) return;
  fs.mkdirSync(SHOTS, {recursive: true});
  await page.screenshot({path: path.join(SHOTS, `${name}.png`), fullPage: true});
}

async function waitFor(predicate, description, timeout = 9000) {
  const start = performance.now();
  do {
    if (await predicate()) return;
    await delay(40);
  } while (performance.now() - start < timeout);
  throw new Error(`Condition not met in ${timeout} ms: ${description}`);
}

async function until(page, fn, arg, timeout) {
  try {
    await waitFor(() => page.evaluate(fn, arg), fn, timeout);
  } catch (error) {
    const state = await page.evaluate(() => ({hash: location.hash, app: document.getElementById('app')?.innerText.slice(0, 600)}))
      .catch(problem => ({unreadable: problem.message}));
    throw new Error(`${error.message}\nPage: ${JSON.stringify(state)}\nProblems: ${JSON.stringify(page.problems)}`, {cause: error});
  }
}

const visible = (page, selector) => until(page, s => {
  const element = document.querySelector(s);
  return element && element.getBoundingClientRect().height > 0;
}, selector);
const text = (page, selector) => page.$eval(selector, n => n.innerText.replace(/\s+/g, ' ').trim());
const go = async (page, hash, selector) => {
  await page.evaluate(h => { location.hash = h; }, hash);
  await visible(page, selector);
};

async function ready(page) {
  await until(page, () => document.querySelector('#connection[data-state="ok"]') &&
    document.querySelector('#frame:not([hidden])')?.naturalWidth > 0);
  await visible(page, '#story .card');
}

async function pick(page, fx, run) {
  return pickSession(page, fx.sessions[run] ?? run);
}

/** Select a run by its session id (or a `fx.sessions` key through `pick`). */
async function pickSession(page, session) {
  await until(page, s => [...(document.getElementById('runpick')?.options || [])].some(o => o.value === s), session);
  await page.select('#runpick', session);
  await until(page, async s => (await import('/app/data.js')).store.summary?.session === s, session);
}

async function noOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1);
}

module.exports = {startFixture, launch, open, shot, until, waitFor, visible, text, go, ready, pick, pickSession, noOverflow};
