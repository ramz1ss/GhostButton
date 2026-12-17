"""Bounded, local-first Playwright scanner. Findings are evidence, not proof of intent."""
import base64
import os
import re
import shutil
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit, urljoin

from playwright.sync_api import sync_playwright, Error as BrowserError

from . import __version__
from .evidence import classify


def validate_url(url):
    p = urlsplit(url)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('Enter an HTTP(S) URL without embedded credentials.')
    _ = p.port
    return url


def origin(url):
    p = urlsplit(url)
    return (p.scheme, p.hostname, p.port or (443 if p.scheme == 'https' else 80))


DOM_SCRIPT = r'''() => {
  const visible = e => !!(e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none');
  const label = e => (e.getAttribute('aria-label') || e.innerText || e.getAttribute('title') || e.value || e.getAttribute('alt') || '').trim().replace(/\s+/g,' ').slice(0,120);
  const selector = e => { if(e.id) return '#'+CSS.escape(e.id); const parts=[]; while(e && e!==document.body && parts.length<12){const tag=e.localName; const siblings=[...e.parentElement.children].filter(x=>x.localName===tag);parts.unshift(tag+':nth-of-type('+(siblings.indexOf(e)+1)+')');e=e.parentElement;}return 'body > '+parts.join(' > '); };
  const controls = [...document.querySelectorAll('button,a,[role=button],input[type=button],input[type=submit]')].filter(visible).slice(0,250).map(e=>({label:label(e),selector:selector(e),tag:e.localName,href:e.getAttribute('href'),disabled:e.matches(':disabled,[aria-disabled=true]'),safe:e.getAttribute('data-ghost-safe')==='true',role:e.getAttribute('role'),type:e.getAttribute('type'),hasForm:!!(e.form || e.closest('form')),safeForm:!!(e.form && e.form.getAttribute('data-ghost-safe')==='true' && (e.getAttribute('formmethod') || e.form.method).toLowerCase()==='get')}));
  const placeholders = [...document.querySelectorAll('p,h1,h2,h3,span,td')].filter(e=>visible(e)&&e.children.length===0&&/\blorem ipsum\b|\bcoming soon\b|\bTODO\b|\bplaceholder text\b|\bexample data\b|\bmock data\b/i.test(e.innerText||'')).slice(0,20).map(e=>({label:label(e),selector:selector(e)}));
  const overflow = [...document.querySelectorAll('body *')].filter(e=>visible(e)&&e.getBoundingClientRect().right>document.documentElement.clientWidth+4&&e.getBoundingClientRect().width>10).slice(0,5).map(e=>({label:label(e)||e.localName,selector:selector(e)}));
  return {controls,placeholders,overflow,width:document.documentElement.clientWidth,scrollWidth:document.documentElement.scrollWidth,title:document.title};
}'''

# Deliberately avoid raw HTML: timestamps, style churn and hidden mutations are
# not reliable evidence of an observable interaction.
STATE_SCRIPT = r"""() => {
  const visible = e => !!(e.getClientRects().length &&
    getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none');
  const states = [...document.querySelectorAll('input,select,textarea,[aria-expanded],[aria-pressed],[aria-selected],dialog,[role=dialog]')]
    .filter(visible).slice(0,250).map(e => [e.id, e.value ?? null, e.checked ?? null,
      e.getAttribute('aria-expanded'), e.getAttribute('aria-pressed'), e.getAttribute('aria-selected'), e.open ?? null]);
  return {url:location.href, text:document.body.innerText, states, scroll:scrollY,
    busy:[...document.querySelectorAll('[aria-busy=true],[role=progressbar]')].some(visible)};
}"""
VIEWPORTS = {'desktop': {'width': 1440, 'height': 900},
             'mobile': {'width': 390, 'height': 844}}
OBSERVATION_MS = 1200


class Recorder:
    """Track only requests initiated during this recorder's observation window."""
    def __init__(self, page):
        self.requests = {}
        self.errors = []
        self.console = []
        self.dialogs = []
        self.popups = []
        self.active = True
        page.on('request', self.request)
        page.on('response', self.response)
        page.on('requestfailed', self.failed)
        page.on('pageerror', self.error)
        page.on('console', self.log)
        page.on('dialog', self.dialog)
        page.on('popup', self.popup)

    def reset(self):
        self.requests.clear()
        self.errors.clear()
        self.console.clear()
        self.dialogs.clear()
        self.popups.clear()

    def request(self, r):
        if self.active and r.resource_type in ('xhr', 'fetch', 'document', 'script', 'stylesheet'):
            self.requests[r] = dict(method=r.method, url=r.url, resource_type=r.resource_type,
                                    state='pending', status=None)

    def response(self, r):
        if r.request in self.requests:
            self.requests[r.request].update(state='response', status=r.status)

    def failed(self, r):
        if r in self.requests:
            state = 'blocked' if r.method not in ('GET', 'HEAD', 'OPTIONS') else (
                'cancelled' if 'ERR_ABORTED' in (r.failure or '') else 'failed')
            self.requests[r].update(state=state, failure=r.failure)

    def error(self, e):
        if self.active:
            self.errors.append(str(e)[:600])

    def log(self, msg):
        if self.active and msg.type == 'error':
            self.console.append(msg.text[:600])

    def dialog(self, d):
        if self.active:
            self.dialogs.append(d.type)
        d.dismiss()

    def popup(self, page):
        if self.active:
            self.popups.append(page)

    def network(self):
        return list(self.requests.values())


def launch_browser(p):
    executable = os.getenv('GHOSTBUTTON_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
    return p.chromium.launch(headless=True, **({'executable_path': executable} if executable else {}))


def read_only(route):
    if route.request.method not in ('GET', 'HEAD', 'OPTIONS'):
        route.abort()
    else:
        route.continue_()


def scan(url, *, probe=False, max_links=12, timeout_ms=12000, screenshot=None,
         capture_evidence=True):
    validate_url(url)
    if not 0 <= max_links <= 30:
        raise ValueError('max_links must be between 0 and 30')
    started = time.monotonic()
    issues, checks, pages, observations = [], [], [], []
    seen = set()
    visuals = {}

    def add(kind, severity, title, evidence, location, selector=None):
        key = (kind, location, selector or evidence)
        if key in seen:
            return
        seen.add(key)
        issues.append(dict(id=f'GB-{len(issues)+1:03}', kind=kind, severity=severity,
                           title=title, evidence=str(evidence)[:600], url=location, selector=selector))

    def check(name, status, detail):
        checks.append(dict(name=name, status=status, detail=detail))

    def capture(page, selector=None):
        if not capture_evidence:
            return None
        try:
            # Scroll only for static evidence, after the observation is complete.
            if selector:
                page.locator(selector).first.scroll_into_view_if_needed(timeout=1000)
            data = page.screenshot(type='jpeg', quality=45, animations='disabled', timeout=3000)
        except BrowserError:
            return None
        key = f'capture-{len(visuals)+1:03}'
        visuals[key] = 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')
        return key

    def observe(kind, viewport, label, selector, expected, actual, status, classification,
                recommendation, *, url, network=(), errors=(), console=(), visual=None, before=None,
                signals=None):
        observations.append(dict(id=f'OBS-{len(observations)+1:03}', kind=kind, viewport=viewport,
            label=label, selector=selector, url=url, expected=expected, actual=actual,
            status=status, classification=classification, recommendation=recommendation,
            network=list(network), runtime_errors=list(errors), console_errors=list(console),
            visual_evidence=visual, before_evidence=before, signals=signals or {}))

    def context(browser, view):
        ctx = browser.new_context(viewport=VIEWPORTS[view], is_mobile=view=='mobile',
            has_touch=view=='mobile', device_scale_factor=1, accept_downloads=False,
            service_workers='block')
        ctx.route('**/*', read_only)
        return ctx

    def inspect_load(rec, actual):
        for r in rec.network():
            if (r.get('status') or 0) >= 400:
                add('network','error',f'HTTP {r["status"]} response',f'{r["method"]} {r["url"]}',actual)
            elif r['state']=='failed':
                add('network','warning','Request failed',f'{r["method"]} {r["url"]}: {r.get("failure")}',actual)
        for err in rec.errors:
            add('runtime','error','Uncaught JavaScript error',err,actual)

    def probe_one(browser, actual, c, view):
        ctx = context(browser, view)
        try:
            page = ctx.new_page()
            rec = Recorder(page)
            before_image = after_image = None
            before = after = {}
            exc = None
            try:
                page.goto(actual, wait_until='domcontentloaded', timeout=timeout_ms)
                page.wait_for_timeout(350)
                target = page.locator(c['selector'])
                target.scroll_into_view_if_needed(timeout=2500)
                before_image = capture(page)
                before = page.evaluate(STATE_SCRIPT)
                rec.reset()
                target.click(timeout=2500)
                page.wait_for_timeout(OBSERVATION_MS)
                after = page.evaluate(STATE_SCRIPT)
            except BrowserError as e:
                exc = str(e)[:600]
            network = rec.network()
            errors, console = list(rec.errors), list(rec.console)
            changed = bool(before and after and any(before[k] != after[k] for k in ('url','text','states','scroll')))
            busy = bool(after.get('busy') and not before.get('busy'))
            status, classification, detail, recommendation = classify(
                changed=changed, network=network, errors=errors, busy=busy,
                dialog=bool(rec.dialogs), popup=bool(rec.popups), click_error=exc)
            if exc:
                detail += ' ' + exc
            rec.active = False
            after_image = capture(page)
            observe('interaction', view, c['label'] or 'Unlabeled button', c['selector'],
                'Activation produces an intended observable result without errors.', detail, status,
                classification, recommendation, url=actual, network=network, errors=errors,
                console=console, visual=after_image, before=before_image,
                signals=dict(ui_changed=changed, loading=busy, dialogs=list(rec.dialogs),
                             popup_count=len(rec.popups), observation_ms=OBSERVATION_MS))
            if classification == 'unresponsive':
                add('ghost','review','No observable button response',
                    f'Clicked {c["label"]!r}; no observed response within {OBSERVATION_MS} ms ({view}).',
                    actual,c['selector'])
            elif classification == 'runtime_error':
                add('runtime','error','Interaction JavaScript error','; '.join(errors),actual,c['selector'])
            elif classification == 'network_failure':
                failed = [f'{r["method"]} {r["url"]}: {r.get("status") or r.get("failure")}'
                          for r in network if r['state']=='failed' or (r.get('status') or 0)>=400]
                add('network','error','Interaction network failure','; '.join(failed),actual,c['selector'])
            elif status == 'inconclusive':
                add('ghost','review','Button probe inconclusive',detail,actual,c['selector'])
        finally:
            ctx.close()

    with sync_playwright() as p:
        browser = launch_browser(p)
        try:
            actual = url
            for view in VIEWPORTS:
                if view=='mobile' and not pages:
                    break
                ctx = context(browser, view)
                try:
                    page = ctx.new_page()
                    rec = Recorder(page)
                    resp = None
                    try:
                        resp = page.goto(actual,wait_until='domcontentloaded',timeout=timeout_ms)
                        page.wait_for_timeout(700 if view=='desktop' else 400)
                        dom = page.evaluate(DOM_SCRIPT)
                    except BrowserError as e:
                        add('navigation','error','Page could not load',str(e),actual)
                        check('Page load' if view=='desktop' else 'Mobile viewport','failed',str(e)[:200])
                        continue
                    if not resp or resp.status>=400:
                        check('Page load' if view=='desktop' else 'Mobile viewport','failed',
                              f'HTTP {resp.status if resp else "unknown"}')
                    elif view=='desktop':
                        check('Page load','passed',f'HTTP {resp.status}')
                    if view=='desktop':
                        actual = page.url
                        pages.append(actual)
                        if screenshot:
                            page.screenshot(path=str(screenshot),full_page=False,timeout=timeout_ms)
                    inspect_load(rec,actual)
                    controls=dom['controls']
                    if view=='desktop':
                        check('Visible controls','passed',f'{len(controls)} inspected (maximum 250)')
                    for c in controls:
                        if c['disabled']:
                            continue
                        if not c['label']:
                            add('accessibility','warning','Control has no obvious label',
                                'Visible interactive element has no detected text or accessible label.',actual,c['selector'])
                        if c['tag']=='a' and (not c['href'] or c['href'].strip() in ('#','javascript:void(0)','javascript:void(0);')):
                            add('ghost','review','Possible placeholder link',
                                f'{c["label"] or "Unlabeled link"}: href={c["href"]!r}. JavaScript navigation may be intentional.',
                                actual,c['selector'])
                    for item in dom['placeholders']:
                        add('placeholder','review','Possible unfinished content',item['label'],actual,item['selector'])
                        observe('content',view,item['label'],item['selector'],'Production-ready content.',
                            f'Possible placeholder: {item["label"]}', 'inconclusive','placeholder',
                            'Confirm whether this text is intentional; replace unfinished content.',
                            url=actual,visual=capture(page,item['selector']))
                    if view=='desktop':
                        seen_links=set()
                        for c in controls:
                            if len(seen_links)>=max_links:
                                break
                            h=c['href']
                            if not h or h.startswith(('#','javascript:','mailto:','tel:')):
                                continue
                            dest=urljoin(actual,h).split('#')[0]
                            try:
                                validate_url(dest)
                                if origin(dest)!=origin(actual):
                                    continue
                            except ValueError:
                                continue
                            if dest==actual.split('#')[0] or dest in seen_links:
                                continue
                            if re.search(r'logout|sign.?out|delete|remove|unsubscribe|checkout|purchase|reset|destroy',dest,re.I):
                                continue
                            seen_links.add(dest)
                            net=dict(method='HEAD',url=dest,status=None,state='pending')
                            try:
                                r=ctx.request.head(dest,timeout=min(timeout_ms,4000),max_redirects=0)
                                net.update(status=r.status,state='response')
                                r.dispose()
                                if net['status'] in (404,410) or net['status']>=500:
                                    status,classification='fail','broken_link'
                                    add('link','error' if net['status'] in (404,410) else 'warning',
                                        f'Link returned HTTP {net["status"]}',dest,actual,c['selector'])
                                elif 200<=net['status']<300:
                                    status,classification='pass','link_reachable'
                                else:
                                    status,classification='inconclusive','link_inconclusive'
                            except BrowserError as e:
                                net.update(state='failed',failure=str(e)[:600])
                                status,classification='inconclusive','link_inconclusive'
                                add('link','review','Link check inconclusive',f'{dest}: {e}',actual,c['selector'])
                            observe('link',view,c['label'],c['selector'],'Same-origin destination responds successfully.',
                                f'HEAD HTTP {net["status"]}' if net['status'] else 'HEAD request failed',
                                status,classification,'Verify the destination with a normal GET; fix the route if broken.',
                                url=actual,network=[net],visual=capture(page,c['selector']))
                        check('Internal links','passed',f'{len(seen_links)} HEAD requests; unsupported HEAD and redirects are not verified')
                    width,scroll=dom['width'],dom['scrollWidth']
                    overflow=scroll>VIEWPORTS[view]['width']+4
                    if view=='mobile':
                        selector=dom['overflow'][0]['selector'] if dom['overflow'] else None
                        if overflow:
                            add('mobile','warning','Horizontal overflow on mobile',
                                f'Document width {scroll}px vs viewport 390px.',actual,selector)
                        if width>400:
                            add('mobile','review','Mobile viewport may be missing',f'Layout viewport is {width}px on a 390px emulated screen.',actual)
                        check('Mobile viewport','passed',f'{width}px layout; {scroll}px document')
                    if view=='mobile' or overflow:
                        observe('layout',view,'Horizontal overflow',dom['overflow'][0]['selector'] if dom['overflow'] else None,
                            'Document fits the viewport.',f'Document {scroll}px; viewport {VIEWPORTS[view]["width"]}px.',
                            'fail' if overflow else 'pass','layout_overflow' if overflow else 'layout_fits',
                            'Inspect fixed widths and responsive CSS; confirm intentionally scrollable elements.',
                            url=actual,visual=capture(page,dom['overflow'][0]['selector'] if dom['overflow'] else None))
                    elif view=='desktop':
                        observe('layout',view,'Horizontal overflow',None,'Document fits the viewport.',
                            f'Document {scroll}px; viewport 1440px.','pass','layout_fits','No horizontal document overflow observed.',
                            url=actual,visual=capture(page))
                    if probe:
                        eligible=[c for c in controls if c['safe'] and not c['disabled'] and
                                  c['tag']=='button' and (not c['hasForm'] or c['safeForm'])][:15]
                    else:
                        eligible=[]
                finally:
                    ctx.close()
                if probe:
                    for c in eligible:
                        probe_one(browser,actual,c,view)
                    check('Opt-in button probes' if view=='desktop' else 'Mobile button probes','passed',
                          f'{len(eligible)} explicitly marked buttons attempted')
                elif view=='desktop':
                    check('Opt-in button probes','skipped','Enable probes for buttons marked data-ghost-safe="true"')
        finally:
            browser.close()
    counts={k:sum(x['severity']==k for x in issues) for k in ('error','warning','review')}
    score=max(0,100-12*counts['error']-5*counts['warning']-2*counts['review']) if pages else None
    return dict(version=__version__,url=url,scanned_at=datetime.now(timezone.utc).isoformat(),
        duration_seconds=round(time.monotonic()-started,2),score=score,counts=counts,issues=issues,
        checks=checks,pages=pages,probe=probe,observations=observations,visuals=visuals,
        limitations=['One page, up to 250 visible controls and bounded same-origin HEAD checks.',
            'Non-read HTTP methods are blocked; blocked writes are inconclusive, not verified failures.',
            'Explicitly opted-in buttons only (up to 15 per viewport); GET forms require both form and button opt-in.',
            'Interactions are observed for 1200 ms; background work, invisible effects, delayed changes and custom loading indicators may be missed.',
            'HTTP success and observed UI changes do not prove the intended business outcome.',
            'No authentication, backend verification, or general AI-based mock-data detection.',
            'Review findings are hypotheses; score is a heuristic, not a release certification.'])
