"""Browser QA for a locally running, disposable-data instance.
Usage: NAV12_TEST_URL=http://127.0.0.1:5002 python tests/browser_review.py
The server MUST be launched with DATA_DIR pointing to disposable test storage.
"""
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import expect, sync_playwright

BASE=os.environ.get('NAV12_TEST_URL','http://127.0.0.1:5002')
OUT=Path(os.environ.get('NAV12_QA_OUTPUT','work/browser-review'))
OUT.mkdir(parents=True,exist_ok=True)
report={'checks':[], 'screenshots':[], 'errors':[], 'failed_requests':[], 'engine_limits':[]}
def passed(name): report['checks'].append(name)
def no_overflow(page,label):
    sizes=page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
    assert sizes['scroll']<=sizes['width']+1,(label,sizes)

def open_brands(page, touch=False):
    trigger = page.locator('.nv-brands summary')
    if touch:
        trigger.tap()
    else:
        trigger.click()
    # Wait for the expanding menu to settle before hovering or tapping a row.
    page.locator('.nv-shared-menu.is-open').evaluate(
        'menu => Promise.all(menu.getAnimations().map(animation => animation.finished))')

def screenshot(page,name,full=True):
    # Resolve lazy media throughout page before full-page screenshot.
    page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i=>i.loading='eager')")
    page.evaluate("async () => { await Promise.all(Array.from(document.querySelectorAll('.nv-photo img')).map(i=>i.decode().catch(()=>{}))); }")
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT/(name+'.png')),full_page=full)
    report['screenshots'].append(name+'.png')

def guest_catalogue(browser):
    guest = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True,
                             has_touch=True, reduced_motion='reduce')
    guest.goto(BASE + '/collection')
    # The first car and all three filter controls fit on the opening screen.
    expect(guest.locator('.nv-grid .nv-card').first).to_be_in_viewport()
    for control in ('#search-cars', '.nv-filter-options summary', '.nv-filter-submit'):
        expect(guest.locator(control)).to_be_in_viewport(ratio=1)
    guest.locator('.nv-browse').tap()
    expect(guest.locator('#catalogue-title')).to_be_in_viewport()
    expect(guest.locator('#brand-filter')).to_be_hidden()
    guest.locator('#search-cars').fill('Porsche')
    guest.locator('.nv-filter-submit').tap()
    expect(guest.locator('.nv-card')).to_have_count(2)
    expect(guest.locator('.nv-card h3').first).to_be_in_viewport()
    assert guest.locator('#catalogue-title').bounding_box()['y'] >= guest.locator('.site-header').bounding_box()['height']
    guest.locator('.nv-filter-options summary').tap()
    guest.locator('#engine-filter').select_option('flat-six')
    guest.locator('.nv-filter-submit').tap()
    expect(guest.locator('.nv-filter-options summary')).to_contain_text('1 active')
    guest.locator('#car-porsche-911-turbo-s .nv-card-link').tap()
    guest.get_by_role('link', name='Results', exact=True).tap()
    guest.wait_for_url('**/collection?*#car-porsche-911-turbo-s', timeout=6000)
    expect(guest.locator('#car-porsche-911-turbo-s h3')).to_be_in_viewport()
    expect(guest.locator('#search-cars')).to_have_value('Porsche')
    expect(guest.locator('#engine-filter')).to_have_value('flat-six')
    expect(guest.locator('.nv-card')).to_have_count(2)
    guest.get_by_role('link', name='Reset filters').tap()
    expect(guest.locator('.nv-card')).to_have_count(24)
    # On narrow two-column layouts the longer hybrid figures need room
    # alongside the save action, or a row of their own.
    guest.set_viewport_size({'width': 570, 'height': 844})
    guest.evaluate("document.fonts.ready")
    collisions = guest.locator('.nv-grid .nv-card').evaluate_all("""cards => cards.filter(card => {
        const save = card.querySelector('.nv-favourite-button').getBoundingClientRect();
        return [...card.querySelectorAll('.nv-card-specs span')].some(spec => {
            const rect = spec.getBoundingClientRect();
            return rect.right > save.left && rect.left < save.right &&
                   rect.bottom > save.top && rect.top < save.bottom;
        });
    }).map(card => card.id)""")
    assert not collisions, collisions
    assert not guest.context.cookies()
    guest.close()
    passed('Guest phone search, filters, return to the selected car and reset without cookies')


with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox'])
    report['browser']=browser.version
    guest_catalogue(browser)
    report['environment']='Linux headless Chromium on cloud host; no physical mobile device'
    context=browser.new_context(viewport={'width':1280,'height':900})
    page=context.new_page()
    page.on('pageerror',lambda error:report['errors'].append(str(error)))
    page.on('console',lambda message:report['errors'].append(message.text) if message.type=='error' else None)
    page.on('requestfailed',lambda request:report['failed_requests'].append(request.url))
    username=f'Review{int(time.time())}'
    page.goto(BASE+'/signup');page.locator('[name=username]').fill(username);page.locator('[name=password]').fill('Disposable-review-2026');page.locator('.account-form button[type=submit]').click()
    assert page.url.endswith('/dashboard');assert page.locator('.nv-engine-teaser').is_visible()
    passed('Browser signup signs in and opens the dashboard with the V12 study link')
    screenshot(page,'after-dashboard')
    page.get_by_role('link',name='Find your first car').click()
    assert page.url.endswith('/collection');assert page.locator('.nv-card').count()==24
    screenshot(page,'collection-desktop');screenshot(page,'collection-desktop-viewport',False)
    report['navigation_timing']=page.evaluate("({duration:performance.getEntriesByType('navigation')[0].duration,domContentLoaded:performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,resourceBytes:performance.getEntriesByType('resource').reduce((sum,r)=>sum+r.transferSize,0)})")
    # Hover delay, movement into panel, single preview, model navigation and Back.
    open_brands(page)
    name=page.locator('.nv-brands-dropdown [data-brand-link]').nth(1)
    name.hover();panel=page.locator('#nav-brands-lamborghini');panel.wait_for(state='visible');page.wait_for_timeout(350)
    expect(panel.locator('.nv-preview-model')).to_have_count(2)
    expect(panel.locator('.nv-preview-model[href="/cars/lamborghini-huracan-sto"]')).to_be_visible()
    revuelto = panel.locator('.nv-preview-model[href="/cars/lamborghini-revuelto"]')
    revuelto.hover()
    page.wait_for_timeout(250)
    assert panel.is_visible();assert page.locator('.nv-brand-preview:visible').count()==1
    screenshot(page,'brand-preview-desktop',False)
    revuelto.click();assert page.url.endswith('/cars/lamborghini-revuelto')
    page.go_back();assert page.url.endswith('/collection')
    passed('Hover preview, pointer travel, single-panel visibility, direct model link and Back')
    # Park the pointer outside the expanding menu before keyboard navigation.
    page.mouse.move(0, 0)
    page.locator('.nv-brands summary').press('ArrowDown')
    name=page.locator('.nv-brands-dropdown [data-brand-link]').nth(2);name.focus()
    panel=page.locator('#nav-brands-porsche');assert panel.is_visible()
    page.keyboard.press('Tab');assert page.locator('.nv-brands-dropdown [aria-label="Preview Porsche"]').evaluate('(el)=>el===document.activeElement')
    page.keyboard.press('Tab');assert panel.locator('.nv-preview-close').evaluate('(el)=>el===document.activeElement')
    models = panel.locator('.nv-preview-model')
    expect(models).to_have_count(2)
    for model in models.all():
        page.keyboard.press('Tab')
        expect(model).to_be_focused()
    page.keyboard.press('Escape');assert not panel.is_visible();assert page.locator('.nv-brands-dropdown [aria-label="Preview Porsche"]').get_attribute('aria-expanded')=='false'
    page.keyboard.press('Tab');assert page.locator('.nv-brands-dropdown [data-brand-link]').nth(3).evaluate('(el)=>el===document.activeElement')
    page.keyboard.press('Escape');page.keyboard.press('Escape')
    passed('Keyboard preview, logical Tab order, Escape return focus, no focus trap')
    # Rapid hover switches never leave stacked/stuck panels.
    open_brands(page)
    for index in [0,2,1,7,4,0,1]:page.locator('.nv-brands-dropdown [data-brand-link]').nth(index).hover()
    expect(page.locator('#nav-brands-lamborghini')).to_be_visible()
    expect(page.locator('.nv-brand-preview:visible')).to_have_count(1)
    page.locator('h1').hover()
    expect(page.locator('.nv-brand-preview:visible')).to_have_count(0)
    page.keyboard.press('Escape')
    page.locator('.nv-brands-dropdown').wait_for(state='hidden')
    passed('Rapid hover switching and pointer dismissal')
    page.locator('.nv-directory [data-brand-link]').nth(1).focus();page.wait_for_timeout(300)
    assert page.locator('#directory-lamborghini').is_visible()
    page.keyboard.press('Escape')
    passed('Directory keyboard focus survives automatic scrolling')
    page.locator('#search-cars').fill('812');page.locator('.nv-filter-submit').click();assert page.locator('.nv-card').count()==1;assert 'q=812' in page.url
    page.reload();assert page.locator('#search-cars').input_value()=='812'
    page.locator('#brand-filter').select_option('porsche');page.locator('.nv-filter-submit').click();assert page.locator('.nv-empty').is_visible()
    page.get_by_role('link',name='Reset filters').click()
    expect(page.locator('.nv-card')).to_have_count(24)
    page.locator('#powertrain-filter').select_option('Plug-in hybrid')
    page.locator('.nv-filter-submit').click()
    expect(page.locator('.nv-card')).to_have_count(2)
    page.locator('#powertrain-filter').select_option('Mild hybrid')
    page.locator('.nv-filter-submit').click()
    expect(page.locator('.nv-card-link')).to_have_attribute('href', '/cars/audi-rs6-avant')
    passed('Search, combined filters, URL reload state, accurate counts, empty state and reset')
    page.goto(BASE+'/brands/lamborghini');screenshot(page,'brand-desktop')
    page.goto(BASE+'/cars/lamborghini-revuelto');screenshot(page,'model-desktop')
    total = page.locator('[data-gallery-image]').count()
    assert total == 6
    expect(page.get_by_role('tab', name='V12', exact=True)).to_have_attribute('aria-selected', 'true')
    page.get_by_role('tab', name='V12', exact=True).press('ArrowRight')
    expect(page.locator('#component-front')).to_be_visible()
    expect(page.locator('[data-part=front]')).to_have_class('is-active')
    page.locator('.rv-drivetrain').click(position={
        'x': page.locator('.rv-drivetrain').bounding_box()['width'] * .43,
        'y': page.locator('.rv-drivetrain').bounding_box()['height'] * .5,
    })
    expect(page.locator('#component-battery')).to_be_visible()
    expect(page.locator('[data-part=battery]')).to_have_class('is-active')
    page.get_by_role('tab', name='Rear motor').click()
    expect(page.locator('#component-rear')).to_be_visible()
    passed('Revuelto engine components respond to the diagram, keyboard and tabs')
    page.locator('[data-gallery-image]').nth(0).click();assert page.locator('dialog').is_visible()
    page.get_by_role('button',name='Next photograph',exact=True).click();assert page.locator('[data-gallery-counter]').inner_text()==f'2 / {total}'
    page.keyboard.press('ArrowLeft');assert page.locator('[data-gallery-counter]').inner_text()==f'1 / {total}'
    page.keyboard.press('Escape');assert not page.locator('dialog').is_visible()
    assert page.locator('[data-gallery-image]').nth(0).evaluate('(el)=>el===document.activeElement')
    passed('Gallery dialog, next/previous, arrow keys, Escape, focus restoration')
    for width in [360,390,768,1280,1920]:
        page.set_viewport_size({'width':width,'height':900 if width>=768 else 844})
        for route in ['/collection','/brands/lamborghini','/cars/lamborghini-revuelto','/cars/bentley-continental-gt-speed','/cars/ferrari-812-superfast','/brands/lotus','/cars/jaguar-f-type-r']:
            page.goto(BASE+route);no_overflow(page,f'{width}: {route}')
        passed(f'No horizontal overflow: {width}px collection, brand, model, long model title')
        if width in [360,390,768,1920]:
            page.goto(BASE+'/collection');screenshot(page,f'collection-{width}')
        if width==390:
            screenshot(page,'collection-mobile-viewport',False)
            page.goto(BASE+'/brands/lamborghini');screenshot(page,'brand-mobile')
            page.goto(BASE+'/cars/lamborghini-revuelto');screenshot(page,'model-mobile')
    page.set_viewport_size({'width':1280,'height':900});page.goto(BASE+'/collection')
    page.evaluate("document.documentElement.style.zoom='2'");page.wait_for_timeout(200);no_overflow(page,'200% CSS zoom');screenshot(page,'collection-zoom200',False)
    passed('200% CSS layout zoom (browser UI zoom not automated)')
    page.evaluate("document.documentElement.style.zoom='1'")
    state=context.storage_state()
    mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1,storage_state=state)
    touch=mobile.new_page();touch.goto(BASE+'/collection');open_brands(touch, touch=True);toggle=touch.locator('.nv-brands-dropdown [aria-label="Preview Lamborghini"]');toggle.tap();assert toggle.get_attribute('aria-expanded')=='true';preview=touch.locator('#nav-brands-lamborghini');bounds=preview.bounding_box();assert bounds['x']>=0 and bounds['x']+bounds['width']<=390
    expect(preview.locator('.nv-preview-model')).to_have_count(2)
    assert bounds['y'] >= 0 and bounds['y'] + bounds['height'] <= 844
    screenshot(touch,'brand-preview-mobile',False)
    preview.locator('.nv-preview-close').tap();assert toggle.get_attribute('aria-expanded')=='false'
    touch.locator('.nv-brands-dropdown [data-brand-link]').nth(1).tap();touch.wait_for_url(BASE+'/brands/lamborghini');assert touch.url.endswith('/brands/lamborghini')
    passed('Touch: separate labelled preview toggle, close, viewport fit, brand first-tap navigation')
    reduced=browser.new_context(viewport={'width':1280,'height':900},reduced_motion='reduce',storage_state=state)
    reduced_page=reduced.new_page();reduced_page.goto(BASE+'/collection');open_brands(reduced_page);reduced_page.locator('.nv-brands-dropdown [data-brand-link]').nth(1).focus()
    assert reduced_page.locator('#nav-brands-lamborghini').evaluate("el=>getComputedStyle(el).animationName")=='none'
    assert reduced_page.locator('.nv-feature img').evaluate("el=>getComputedStyle(el).transitionDuration")=='0s'
    passed('Reduced motion removes animations/transitions and retains previews')
    reduced_page.goto(BASE+'/cars/ferrari-812-superfast')
    assert reduced_page.locator('.sf-intro h1').evaluate("el=>getComputedStyle(el).animationName")=='none'
    expect(reduced_page.locator('[data-value]')).to_have_count(4)
    for value in reduced_page.locator('[data-value]').all():
        expect(value).to_have_text(value.get_attribute('data-value'))
    passed('Reduced motion keeps the 812 performance figures readable without animated counting')
    reduced_page.goto(BASE+'/cars/bugatti-chiron')
    expect(reduced_page.locator('.sf-unknown')).to_have_text('Not verified')
    expect(reduced_page.locator('[data-value="1600"]')).to_have_text('1,600')
    assert reduced_page.locator('.ed-roof').evaluate('el => getComputedStyle(el).animationName') == 'none'
    reduced_page.locator('#tab-engine').press('ArrowRight')
    expect(reduced_page.locator('#component-transmission')).to_be_visible()
    expect(reduced_page.locator('.rv-map .is-active')).to_have_attribute('data-part', 'transmission')
    reduced_page.keyboard.press('End')
    expect(reduced_page.locator('#component-drive')).to_be_visible()
    expect(reduced_page.locator('.rv-map .is-active')).to_have_attribute('data-part', 'drive')
    passed('Chiron keyboard cutaway, reduced motion, four-digit torque and unverified acceleration')
    reduced_page.goto(BASE+'/brands/porsche#year-1972')
    expect(reduced_page.locator('#year-1972')).to_be_visible()
    assert reduced_page.locator('.ms-backdrop img').evaluate("el=>getComputedStyle(el).animationName")=='none'
    reduced_page.get_by_role('tab',name='1972').press('ArrowRight')
    expect(reduced_page.locator('#year-1985')).to_be_visible()
    reduced_page.get_by_role('tab',name='911 Turbo S').click()
    expect(reduced_page.locator('#layout-porsche-911-turbo-s')).to_be_visible()
    expect(reduced_page.locator('.ms-model form[action^="/garage/add/"]')).to_have_count(2)
    passed('Brand chapter links, keyboard timeline, powertrain tabs and member save forms')
    # Browse as a guest without JavaScript or smooth scrolling between actions.
    nojs=browser.new_context(java_script_enabled=False,reduced_motion='reduce',viewport={'width':390,'height':844})
    plain = nojs.new_page()
    plain.goto(BASE+'/cars/lamborghini-revuelto')
    expect(plain.locator('.rv-detail:visible')).to_have_count(4)
    expect(plain.locator('.rv-parts')).to_be_hidden()
    expect(plain.locator('[data-value="1015"]')).to_have_text('1,015')
    plain.get_by_role('link', name='View gallery').click()
    assert plain.url.endswith('#gallery')
    plain.locator('[data-gallery-image]').first.click()
    assert plain.url.endswith('lamborghini-revuelto-opera-unica-1600.jpg')
    passed('Revuelto powertrain text, figures and photographs work without JavaScript')
    plain.goto(BASE+'/brands/lotus')
    expect(plain.locator('.ms-era:visible')).to_have_count(5)
    expect(plain.locator('.ms-layout:visible')).to_have_count(2)
    expect(plain.locator('.ms-model a[href^="/login?next=/brands/lotus%23save-"]')).to_have_count(2)
    no_overflow(plain,'Lotus without JavaScript')
    passed('Guest history, engineering and save links work without JavaScript')
    plain.goto(BASE+'/collection')
    plain.locator('#search-cars').fill('911')
    plain.locator('.nv-filter-submit').click()
    expect(plain.locator('.nv-card')).to_have_count(2)
    expect(plain.locator('.nv-card-link[href="/cars/porsche-911-turbo-s"]')).to_be_visible()
    plain.locator('.nv-card-link[href="/cars/porsche-911-gt3"]').click()
    assert plain.url.endswith('/cars/porsche-911-gt3')
    assert plain.locator('#specifications').count() == 1
    plain.locator('[data-gallery-image]').first.click();assert plain.url.endswith('.jpg');plain.go_back()
    expect(plain.locator('.rv-detail:visible')).to_have_count(3)
    expect(plain.locator('.rv-parts')).to_be_hidden()
    plain.goto(BASE+'/cars/ferrari-812-superfast')
    plain.get_by_role('link', name='View gallery').click()
    assert plain.url.endswith('#gallery')
    plain.locator('[data-gallery-image]').last.click()
    assert plain.url.endswith('.jpg')
    assert not nojs.cookies()
    passed('Guest search, car details, gallery and Back work without JavaScript or cookies')
    # Separate context for intentional image failures so main-console report stays meaningful.
    failure=browser.new_context(storage_state=state);broken=failure.new_page();broken.route('**/static/collection/media/**',lambda route:route.abort());broken.goto(BASE+'/collection');broken.wait_for_timeout(500);assert broken.locator('.nv-feature .nv-photo-error').is_visible()
    passed('Image failure presents readable model-specific fallback')
    # Local Chromium throttling only; no device FPS claim.
    cdp=context.new_cdp_session(page);cdp.send('Emulation.setCPUThrottlingRate',{'rate':4});page.goto(BASE+'/collection');open_brands(page);start=time.perf_counter();page.locator('.nv-brands-dropdown [data-brand-link]').nth(1).hover();page.locator('#nav-brands-lamborghini').wait_for(state='visible');report['preview_4x_cpu_ms']=round((time.perf_counter()-start)*1000,1);cdp.send('Emulation.setCPUThrottlingRate',{'rate':1})
    passed('Preview responds under 4x CPU throttle; measured host timing recorded')
    page.goto(BASE+'/dashboard')
    page.locator('.nv-profile summary').click()
    page.locator('form[action="/logout"] button').click()
    page.goto(BASE+'/dashboard')
    assert page.url == BASE+'/login'
    page.goto(BASE+'/cars/ferrari-812-superfast')
    photos = page.locator('[data-gallery-image]')
    expect(photos).to_have_count(6)
    page.get_by_role('button', name='Next hero photo').click()
    expect(page.locator('[data-index]')).to_have_text('02')
    opener = page.get_by_role('link', name='View gallery')
    opener.click()
    viewer = page.get_by_role('dialog')
    expect(viewer).to_be_visible()
    expect(viewer.locator('[data-caption]')).to_have_text(photos.nth(1).get_attribute('data-view'))
    zoom = viewer.locator('[data-zoom]')
    zoom.click()
    expect(zoom).to_have_attribute('aria-pressed', 'true')
    page.keyboard.press('ArrowRight')
    expect(zoom).to_have_attribute('aria-pressed', 'false')
    expect(viewer.locator('[data-caption]')).to_have_text(photos.nth(2).get_attribute('data-view'))
    page.keyboard.press('Escape')
    expect(viewer).not_to_be_visible()
    expect(opener).to_be_focused()
    passed('Guest 812 hero and gallery share the selected view, reset zoom on navigation and restore focus')
    page.goto(BASE+'/cars/mercedes-sl-65-amg#performance')
    expect(page.locator('[data-value="1000"]')).to_have_text('1,000')
    page.locator('#design .sf-frame').click()
    expect(viewer.locator('[data-caption]')).to_have_text('Open roof')
    page.keyboard.press('Escape')
    page.locator('#compare a').click()
    assert urlsplit(page.url).path == '/login'
    assert parse_qs(urlsplit(page.url).query)['next'] == ['/cars/mercedes-sl-65-amg#compare']
    passed('SL 65 AMG live counter, contextual gallery and guest comparison redirect')
    page.goto(BASE+'/brands/ferrari')
    page.locator('.ms-subject').click()
    expect(page.locator('#year-1962')).to_be_visible()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#year-1987')).to_be_visible()
    page.keyboard.press('End')
    expect(page.locator('#year-2021')).to_be_visible()
    page.get_by_role('button', name='Next milestone').click()
    expect(page.locator('#year-1947')).to_be_visible()
    page.get_by_role('tab', name='296 GTB').click()
    expect(page.locator('#layout-ferrari-296-gtb')).to_be_visible()
    expect(page.locator('#layout-ferrari-812-superfast')).to_be_hidden()
    page.get_by_role('button', name='Next 812 Superfast photograph').click()
    expect(page.locator('.ms-counter').first).to_have_text('2 / 6')
    expect(page.locator('.ms-counter').last).to_have_text('1 / 4')
    no_overflow(page, 'Ferrari chapters')
    passed('Ferrari timeline, keyboard controls, engine layouts and independent galleries')
    linked_year = browser.new_page(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    linked_year.goto(BASE+'/brands/ferrari#year-1987')
    expect(linked_year.get_by_role('tab', name='1987')).to_have_attribute('aria-selected', 'true')
    expect(linked_year.locator('.ms-years')).to_be_in_viewport()
    expect(linked_year.locator('#year-1987')).to_be_in_viewport()
    no_overflow(linked_year, 'Ferrari at a linked year')
    linked_year.close()
    passed('A link to a milestone keeps the selected year and timeline controls in view')
    static_page = browser.new_page(java_script_enabled=False, viewport={'width': 360, 'height': 780})
    static_page.goto(BASE+'/brands/ferrari')
    expect(static_page.locator('[data-panel]:visible')).to_have_count(7)
    expect(static_page.locator('.ms-controls:visible')).to_have_count(0)
    no_overflow(static_page, 'Ferrari without JavaScript')
    static_page.close()
    passed('All Ferrari milestones and engine diagrams remain readable without JavaScript')
    filtered = '/collection?q=812&brand=ferrari'
    page.goto(BASE+filtered)
    assert page.url == BASE+filtered
    save_target = filtered + '#save-ferrari-812-superfast'
    page.get_by_role('link', name='Log in to save 812 Superfast to your garage').click()
    login = urlsplit(page.url)
    assert login.path == '/login' and parse_qs(login.query) == {'next': [save_target]}
    page.locator('[name=username]').fill(username)
    page.locator('[name=password]').fill('Disposable-review-2026')
    page.locator('.account-form button[type=submit]').click()
    assert page.url == BASE+save_target
    assert page.locator('form[action="/garage/add/ferrari-812-superfast"]').is_visible()
    passed('Logout protects the dashboard, and guest save restores collection filters after login')
    for name in ('firefox','webkit'):
        try:
            other=getattr(p,name).launch();other.close();report['engine_limits'].append(name+' available but not suite-tested')
        except Exception as error:report['engine_limits'].append(name+': unavailable ('+str(error).splitlines()[0]+')')
    browser.close()
(OUT/'results.json').write_text(json.dumps(report,indent=2)+'\n')
assert not report['errors'],report['errors']
assert not report['failed_requests'],report['failed_requests']
print(json.dumps(report,indent=2))
