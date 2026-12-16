"""Bounded, local-first Playwright scanner. Findings are evidence, not proof of intent."""
import os, re, time, shutil
from datetime import datetime, timezone
from urllib.parse import urlsplit, urljoin
from playwright.sync_api import sync_playwright, Error as BrowserError
from . import __version__

def validate_url(url):
    p = urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:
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
  const controls = [...document.querySelectorAll('button,a,[role=button],input[type=button],input[type=submit]')].filter(visible).slice(0,250).map(e=>({label:label(e),selector:selector(e),tag:e.localName,href:e.getAttribute('href'),disabled:e.matches(':disabled,[aria-disabled=true]'),safe:e.getAttribute('data-ghost-safe')==='true',role:e.getAttribute('role'),type:e.getAttribute('type'),hasForm:!!(e.form || e.closest('form'))}));
  const placeholders = [...document.querySelectorAll('p,h1,h2,h3,span,td')].filter(e=>visible(e)&&e.children.length===0&&/\blorem ipsum\b|\bcoming soon\b|\bTODO\b|\bplaceholder text\b|\bexample data\b|\bmock data\b/i.test(e.innerText||'')).slice(0,20).map(e=>({label:label(e),selector:selector(e)}));
  const overflow = [...document.querySelectorAll('body *')].filter(e=>visible(e)&&e.getBoundingClientRect().right>innerWidth+4&&e.getBoundingClientRect().width>10).slice(0,5).map(e=>({label:label(e)||e.localName,selector:selector(e)}));
  return {controls,placeholders,overflow,width:innerWidth,scrollWidth:document.documentElement.scrollWidth,title:document.title};
}'''

def scan(url, *, probe=False, max_links=12, timeout_ms=12000, screenshot=None):
    validate_url(url)
    if not 0 <= max_links <= 30: raise ValueError('max_links must be between 0 and 30')
    started=time.monotonic(); issues=[]; seen=set(); checks=[]; pages=[]
    def add(kind,severity,title,evidence,location,selector=None):
        key=(kind,location,selector or evidence)
        if key in seen: return
        seen.add(key); issues.append(dict(id=f'GB-{len(issues)+1:03}',kind=kind,severity=severity,title=title,evidence=str(evidence)[:600],url=location,selector=selector))
    def check(name,status,detail): checks.append(dict(name=name,status=status,detail=detail))
    with sync_playwright() as p:
        executable=os.getenv('GHOSTBUTTON_CHROMIUM') or shutil.which('chromium') or shutil.which('chromium-browser')
        browser=p.chromium.launch(headless=True, **({'executable_path':executable} if executable else {}))
        try:
            desktop=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=False,service_workers='block')
            page=desktop.new_page()
            def response(r):
                if r.status>=400 and r.request.resource_type in ('xhr','fetch','document','script','stylesheet'):
                    add('network','error',f'HTTP {r.status} response',f'{r.request.method} {r.url}',page.url if page.url.startswith('http') else url)
            def failed(r):
                if 'ERR_ABORTED' not in (r.failure or ''):
                    add('network','warning','Request failed',f'{r.method} {r.url}: {r.failure}',page.url if page.url.startswith('http') else url)
            page.on('response',response);page.on('requestfailed',failed)
            page.on('pageerror',lambda e:add('runtime','error','Uncaught JavaScript error',str(e),page.url))
            page.on('dialog',lambda d:d.dismiss())
            def read_only(route):
                if route.request.method not in ('GET','HEAD','OPTIONS'):
                    route.abort(); return
                route.continue_()
            desktop.route('**/*',read_only)
            try:
                resp=page.goto(url,wait_until='domcontentloaded',timeout=timeout_ms)
                page.wait_for_timeout(700)
                if not resp or resp.status>=400:
                    check('Page load','failed',f'HTTP {resp.status if resp else "unknown"}')
                else: check('Page load','passed',f'HTTP {resp.status}')
            except BrowserError as exc:
                add('navigation','error','Page could not load',str(exc),url)
                check('Page load','failed','Browser navigation failed')
            if page.url.startswith(('http://','https://')):
                actual=page.url; dom=page.evaluate(DOM_SCRIPT); pages.append(actual)
                controls=dom['controls']; check('Visible controls','passed',f'{len(controls)} inspected (maximum 250)')
                for c in controls:
                    if c['disabled']: continue
                    if not c['label']:
                        add('accessibility','warning','Control has no obvious label','Visible interactive element has no detected text or accessible label.',actual,c['selector'])
                    if c['tag']=='a' and (not c['href'] or c['href'].strip() in ('#','javascript:void(0)','javascript:void(0);')):
                        add('ghost','review','Possible placeholder link',f'{c["label"] or "Unlabeled link"}: href={c["href"]!r}. JavaScript navigation may be intentional.',actual,c['selector'])
                for item in dom['placeholders']:
                    add('placeholder','review','Possible unfinished content',item['label'],actual,item['selector'])
                if screenshot: page.screenshot(path=str(screenshot),full_page=False,timeout=timeout_ms)
                links=[]
                for c in controls:
                    h=c['href']
                    if not h or h.startswith(('#','javascript:','mailto:','tel:')):continue
                    dest=urljoin(actual,h).split('#')[0]
                    try:
                        validate_url(dest)
                        same_origin=origin(dest)==origin(actual)
                    except ValueError:continue
                    if not same_origin or dest==actual.split('#')[0] or dest in links:continue
                    if re.search(r'logout|sign.?out|delete|remove|unsubscribe|checkout|purchase|reset|destroy',dest,re.I):continue
                    links.append(dest)
                tested=0
                for dest in links[:max_links]:
                    tested+=1
                    try:
                        r=desktop.request.head(dest,timeout=min(timeout_ms,4000),max_redirects=0)
                        if r.status in (404,410):add('link','error',f'Link returned HTTP {r.status}',dest,actual)
                        elif r.status>=500:add('link','warning',f'Link returned HTTP {r.status}',dest,actual)
                        r.dispose()
                    except BrowserError as e:add('link','review','Link check inconclusive',f'{dest}: {e}',actual)
                check('Internal links','passed',f'{tested} HEAD requests; unsupported HEAD and redirects are not verified')
                if probe:
                    eligible=[c for c in controls if c['safe'] and not c['disabled'] and not c['hasForm'] and c['tag']=='button'][:15]
                    for c in eligible:
                        try:
                            page.goto(actual,wait_until='domcontentloaded',timeout=timeout_ms);page.wait_for_timeout(250)
                            before=page.evaluate('''() => ({url:location.href,text:document.body.innerText,html:document.body.innerHTML,scroll:scrollY})''')
                            requests=[]; dialogs=[]; popups=[]
                            request_cb=lambda r:requests.append(r.url) if r.resource_type in ('fetch','xhr','document') else None
                            dialog_cb=lambda d:dialogs.append(d.type)
                            popup_cb=lambda p:popups.append(p)
                            page.on('request',request_cb);page.on('dialog',dialog_cb);page.on('popup',popup_cb)
                            try:
                                page.locator(c['selector']).click(timeout=2500);page.wait_for_timeout(500)
                                after=page.evaluate('''() => ({url:location.href,text:document.body.innerText,html:document.body.innerHTML,scroll:scrollY})''')
                                if before==after and not requests and not dialogs and not popups:
                                    add('ghost','review','No observable button response',f'Clicked {c["label"]!r}; no DOM, URL, scroll, dialog, popup or observed API change within 500 ms.',actual,c['selector'])
                            finally:
                                page.remove_listener('request',request_cb);page.remove_listener('dialog',dialog_cb);page.remove_listener('popup',popup_cb)
                                for popup in popups:popup.close()
                        except BrowserError as e:add('ghost','review','Button probe inconclusive',str(e),actual,c['selector'])
                    check('Opt-in button probes','passed',f'{len(eligible)} explicitly marked buttons attempted')
                else:check('Opt-in button probes','skipped','Enable probes for buttons marked data-ghost-safe="true"')
                mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1,accept_downloads=False,service_workers='block')
                mobile.route('**/*',read_only);mp=mobile.new_page();mp.on('dialog',lambda d:d.dismiss())
                try:
                    mp.goto(actual,wait_until='domcontentloaded',timeout=timeout_ms);mp.wait_for_timeout(400)
                    m=mp.evaluate(DOM_SCRIPT)
                    if m['scrollWidth']>m['width']+4:
                        add('mobile','warning','Horizontal overflow on mobile',f'Document width {m["scrollWidth"]}px vs viewport {m["width"]}px.',actual,m['overflow'][0]['selector'] if m['overflow'] else None)
                    if m['width']>400:add('mobile','review','Mobile viewport may be missing',f'Layout viewport is {m["width"]}px on a 390px emulated screen.',actual)
                    check('Mobile viewport','passed',f'{m["width"]}px layout; {m["scrollWidth"]}px document')
                except BrowserError as e:check('Mobile viewport','failed',str(e)[:200])
                mobile.close()
            desktop.close()
        finally:browser.close()
    counts={k:sum(x['severity']==k for x in issues) for k in ('error','warning','review')}
    score=max(0,100-12*counts['error']-5*counts['warning']-2*counts['review']) if pages else None
    return dict(version=__version__,url=url,scanned_at=datetime.now(timezone.utc).isoformat(),duration_seconds=round(time.monotonic()-started,2),score=score,counts=counts,issues=issues,checks=checks,pages=pages,probe=probe,limitations=['One page, up to 250 visible controls and bounded same-origin HEAD checks.','No non-read HTTP methods allowed; this can cause findings on apps requiring writes.','No authentication, backend verification, or general AI-based mock-data detection.','Review findings are hypotheses; score is a heuristic, not a release certification.'])
