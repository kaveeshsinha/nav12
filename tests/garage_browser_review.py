"""Garage regression checks against a disposable in-memory database and local server.

Run: python tests/garage_browser_review.py
Requires Playwright and Chromium. Optional environment variables:
CHROMIUM_PATH overrides the browser executable; NAV12_SCREENSHOT_DIR saves previews.
"""
import logging
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright

FERRARI = 'ferrari-812-superfast'
BUGATTI = 'bugatti-chiron'
PORSCHE = 'porsche-911-gt3'


def check_showroom(page, screenshot):
    def slot(slug):
        return page.locator(f'li[data-slot="{slug}"]')

    def slide(slug):
        return page.locator(f'[data-slide="{slug}"]')

    slots = page.locator('li[data-slot]')
    expect(slots).to_have_count(3)
    expect(slots.first).to_have_attribute('data-slot', FERRARI)
    expect(slide(FERRARI)).to_be_visible()
    expect(slide(FERRARI).locator('[data-promote]')).to_be_hidden()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    # Each featured slide and thumbnail shares one clipped photograph via SVG.
    for slug in (FERRARI, BUGATTI, PORSCHE):
        expect(slide(slug).locator(f'use[href="#art-{slug}"]').first).to_be_attached()
        assert page.locator(f'#art-{slug} image').evaluate('''async source => {
            const image = new Image();
            image.src = source.getAttribute('href');
            await image.decode();
            return image.naturalWidth > 0;
        }''')
    screenshot(page, 'garage-desktop.png')

    page.locator('[data-next]').click()
    expect(slide(BUGATTI)).to_be_visible()
    page.locator('[data-prev]').click()
    expect(slide(FERRARI)).to_be_visible()
    slot(BUGATTI).locator('button[data-preview]').click()
    expect(slide(BUGATTI)).to_be_visible()
    expect(slots.first).to_have_attribute('data-slot', FERRARI)
    slide(BUGATTI).locator('button[data-promote]').click()
    expect(slots.first).to_have_attribute('data-slot', BUGATTI)
    page.reload()
    expect(slots.first).to_have_attribute('data-slot', BUGATTI)
    expect(slide(BUGATTI)).to_be_visible()

    # Drag Porsche up one position without changing the dream car.
    slot(PORSCHE).locator('[data-handle]').drag_to(slot(FERRARI).locator('[data-handle]'))
    expect(slots.nth(1)).to_have_attribute('data-slot', PORSCHE)
    page.reload()
    expect(slots.first).to_have_attribute('data-slot', BUGATTI)
    expect(slots.nth(1)).to_have_attribute('data-slot', PORSCHE)

    compare = page.locator('#garage-compare button[type=submit]')
    engines = page.locator('[data-engine-compare]')
    expect(compare).to_be_disabled()
    slot(BUGATTI).locator('[data-compare-car]').check()
    expect(compare).to_be_disabled()
    # A non-default pair catches links that always open W16 vs flat-six.
    ferrari = slot(FERRARI).locator('[data-compare-car]')
    ferrari.check()
    expect(engines).to_have_attribute('href', '/garage/compare-engines?left=w16&right=na-v12')
    ferrari.uncheck()
    slot(PORSCHE).locator('[data-compare-car]').check()
    expect(compare).to_be_enabled()
    expect(engines).to_be_visible()
    expect(engines).to_have_attribute('href', '/garage/compare-engines?left=w16&right=flat-six')
    compare.click()
    expect(page.locator('.nv-garage-table thead th')).to_have_count(3)
    expect(page.locator('.nv-garage-table thead strong')).to_have_text(['Chiron', '911 GT3'])
    screenshot(page, 'garage-compare.png')

    page.set_viewport_size({'width': 390, 'height': 844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Comparison must scroll inside its region, not the page'
    screenshot(page, 'garage-compare-mobile.png')
    page.goto('/garage')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    # Swiping the car previews a different model without saving a new order.
    page.emulate_media(reduced_motion='reduce')
    photo = slide(BUGATTI).locator('[data-scene]').bounding_box()
    y = photo['y'] + photo['height'] / 2
    page.mouse.move(photo['x'] + photo['width'] * .8, y)
    page.mouse.down()
    page.mouse.move(photo['x'] + photo['width'] * .2, y, steps=5)
    page.mouse.up()
    expect(slide(PORSCHE)).to_be_visible()
    expect(slots.first).to_have_attribute('data-slot', BUGATTI)
    # Exercise the keyboard alternative to dragging, including the disclosure.
    porsche = slot(PORSCHE)
    porsche.locator('details summary').press('Enter')
    rank = porsche.locator('form[data-rank] select[name=position]')
    rank.press('Home')
    expect(rank).to_have_value('1')
    porsche.locator('form[data-rank] button[type=submit]').press('Enter')
    expect(slots.first).to_have_attribute('data-slot', PORSCHE)
    page.reload()
    expect(slide(PORSCHE)).to_be_visible()
    expect(slots.first).to_have_attribute('data-slot', PORSCHE)
    screenshot(page, 'garage-mobile.png')
    porsche.locator('details summary').click()
    porsche.locator('form[data-remove] button[type=submit]').click()
    expect(slots).to_have_count(2)
    expect(porsche).to_have_count(0)
    expect(slots.first).to_have_attribute('data-slot', BUGATTI)
    expect(slide(BUGATTI)).to_be_visible()


def check_full_garage(page, cars):
    page.goto('/garage')
    expect(page.locator('[data-slot]')).to_have_count(len(cars))
    expect(page.locator('.sr-defs image[data-full]')).to_have_count(len(cars) - 1)
    expect(page.locator('.sr-photo')).to_have_count(0)
    first = page.locator('[data-slot]').first.get_attribute('data-slot')

    # Simulate a failed upgrade. The small photo must survive until a retry.
    slug = 'lotus-emira-turbo-se'
    source = page.locator(f'#art-{slug} image')
    preview = source.get_attribute('href')
    full = source.get_attribute('data-full')
    page.route(full, lambda route: route.abort(), times=1)
    with page.expect_event('requestfailed', predicate=lambda req: req.url.endswith(full)):
        page.locator(f'[data-slot="{slug}"] [data-preview]').click()
    expect(source).to_have_attribute('data-full', full)
    expect(source).to_have_attribute('href', preview)
    page.locator('[data-preview]').first.click()

    # A burst of arrow presses should only upgrade the final selection.
    page.evaluate("""() => {
        const next = document.querySelector('[data-next]');
        for (let i = 0; i < 5; i++) next.click();
    }""")
    selected = page.locator('[data-slot][data-selected]').get_attribute('data-slot')
    page.wait_for_function("""slug => !document.querySelector('#art-' + slug + ' image')
        .getAttribute('href').endsWith('-480.webp')""", arg=selected)
    expect(page.locator('.sr-defs image[data-full]')).to_have_count(len(cars) - 2)

    for width in (390, 1440):
        page.set_viewport_size({'width': width, 'height': 950})
        for slug in cars:
            page.locator(f'[data-slot="{slug}"] [data-preview]').evaluate('button => button.click()')
            slide = page.locator(f'[data-slide="{slug}"]')
            expect(slide).to_be_visible()
            expect(slide.locator('.sr-reflection use')).to_have_attribute('href', f'#art-{slug}')
            assert slide.locator('.sr-car').evaluate("""car => {
                const box = car.getBoundingClientRect();
                return box.width > 0 && box.height > 0 && box.left >= 0 &&
                    box.right <= innerWidth && document.documentElement.scrollWidth <= innerWidth;
            }"""), (slug, width)
            page.wait_for_function("""slug => {
                const image = document.querySelector('#art-' + slug + ' image');
                return !image.getAttribute('href').endsWith('-480.webp');
            }""", arg=slug, timeout=5000)
    expect(source).to_have_attribute('href', full)
    expect(page.locator('[data-slot]').first).to_have_attribute('data-slot', first)


def run():
    # Never connect this test to a configured development or production database.
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    os.environ['APP_ENV'] = 'development'
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app
    from collection import CARS
    from werkzeug.serving import make_server

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    output = os.environ.get('NAV12_SCREENSHOT_DIR')

    def screenshot(page, name):
        if output:
            folder = Path(output)
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(folder / name), full_page=True)

    try:
        with sync_playwright() as p:
            options = {'headless': True, 'args': ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu']}
            if os.environ.get('CHROMIUM_PATH'):
                options['executable_path'] = os.environ['CHROMIUM_PATH']
            browser = p.chromium.launch(**options)
            page = browser.new_page(base_url=base, viewport={'width': 1440, 'height': 1050})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/garage')
            expect(page).to_have_url('/login?next=/garage')
            page.goto(base + '/signup')
            page.locator('[name=username]').fill('GarageBrowserQA')
            page.locator('[name=password]').fill('Disposable-garage-2026')
            page.locator('.account-form button[type=submit]').click()
            page.wait_for_url(base + '/dashboard')
            page.locator('.nv-profile summary').click()
            page.locator('form[action="/logout"] button').click()
            page.wait_for_url(base + '/login')
            page.locator('[name=username]').fill('GarageBrowserQA')
            page.locator('[name=password]').fill('Disposable-garage-2026')
            expect(page.locator('.headlight-toggle')).to_be_visible()
            page.locator('.headlight-toggle').click()
            expect(page.locator('#password')).to_have_attribute('type', 'text')
            page.locator('.account-form button[type=submit]').click()
            page.wait_for_url(base + '/dashboard')
            page.goto(base + '/garage')
            expect(page.locator('#empty-garage-title')).to_be_visible()
            for slug in [FERRARI, BUGATTI, PORSCHE]:
                page.goto(base + '/cars/' + slug)
                page.locator(f'form[action="/garage/add/{slug}"] .nv-favourite-button').click()
                expect(page.locator(f'form[action="/garage/remove/{slug}"] button')).to_contain_text('Saved to garage')
            page.goto(base + '/collection?brand=bmw')
            expect(page.locator('.nv-card')).to_have_count(2)
            m3 = page.locator('.nv-card:has(.nv-card-link[href="/cars/bmw-m3-e30"]) .nv-favourite-button')
            m4 = page.locator('.nv-card:has(.nv-card-link[href="/cars/bmw-m4-competition"]) .nv-favourite-button')
            m3.click()
            assert 'brand=bmw' in page.url
            expect(m3).to_contain_text('Saved to garage')
            expect(m4).to_contain_text('Save to garage')
            m3.click()
            assert 'brand=bmw' in page.url
            expect(m3).to_contain_text('Save to garage')
            expect(m4).to_contain_text('Save to garage')
            page.goto(base + '/garage')
            check_showroom(page, screenshot)
            for slug in CARS:
                app.extensions['garage'].add('GarageBrowserQA', slug)
            check_full_garage(page, CARS)
            assert not errors, errors
            browser.close()
            print('Garage checks passed for guests, showroom, ranking, comparisons, removal, filters and desktop/mobile layout.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
