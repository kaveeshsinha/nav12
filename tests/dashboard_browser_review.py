"""Run python tests/dashboard_browser_review.py with Playwright and Chromium.

CHROMIUM_PATH optionally overrides the browser executable. All data is disposable.
"""
import logging
import os
from pathlib import Path
import sys
import threading
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


DRIVER = 'LoungeBrowserQA'
FERRARI = 'ferrari-812-superfast'
CHIRON = 'bugatti-chiron'
GT3 = 'porsche-911-gt3'


def check_actions(page, garage):
    page.goto('/dashboard')
    expect(page).to_have_url('/login')
    page.goto('/signup')
    page.locator('[name=username]').fill(DRIVER)
    page.locator('[name=password]').fill('Disposable-lounge-2026')
    page.locator('.account-form button[type=submit]').click()
    expect(page).to_have_url('/dashboard')
    expect(page.locator('[data-empty]')).to_be_visible()
    expect(page.locator('.dl-card')).to_have_count(3)
    page.set_viewport_size({'width': 820, 'height': 900})
    assert page.locator('.nv-nav-track').evaluate("""nav => {
        const menus = [...nav.querySelectorAll('summary')];
        return menus.length === 5 && menus.every(item => item.offsetTop === menus[0].offsetTop);
    }"""), 'Tablet navigation should fit on one line'
    page.locator('.dl-card img').evaluate_all("""async images => {
        for (const image of images) {
            image.loading = 'eager';
            await image.decode();
        }
    }""")
    page.set_viewport_size({'width': 1440, 'height': 960})
    page.locator(f'form[action="/garage/add/{FERRARI}"] button').click()
    expect(page.locator('[data-hero]')).to_have_attribute('data-hero', FERRARI)
    expect(page.locator('.dl-vacant')).to_have_count(2)
    assert garage.list_slugs(DRIVER) == [FERRARI]

    garage.add(DRIVER, CHIRON)
    garage.add(DRIVER, GT3)
    page.reload()
    saved = garage.list_slugs(DRIVER)
    picks = page.locator('.dl-card').evaluate_all('cards => cards.map(c => c.dataset.model)')
    assert len(set(picks)) == 3 and set(picks).isdisjoint(saved)
    page.locator(f'form[action="/garage/rank/{CHIRON}"] button').click()
    expect(page.locator('[data-hero]')).to_have_attribute('data-hero', CHIRON)
    expect(page.locator('.dl-engine')).to_have_attribute('data-engine', 'w16')
    assert garage.list_slugs(DRIVER) == [CHIRON, FERRARI, GT3]

    switch = page.locator('[data-explode]')
    poster = page.locator('[data-poster]')
    switch.press('Enter')
    expect(switch).to_have_attribute('aria-pressed', 'true')
    expect(poster).to_have_attribute('src', '/static/engine/posters/w16-exploded.webp')
    poster.evaluate('img => img.decode()')
    switch.click()
    expect(switch).to_have_attribute('aria-pressed', 'false')
    expect(poster).to_have_attribute('src', '/static/engine/posters/w16.webp')

    duel = page.locator('.dl-duel a[href^="/garage/compare?"]')
    pair = parse_qs(urlsplit(duel.get_attribute('href')).query)['car']
    assert pair[0] == CHIRON and len(set(pair)) == 2 and set(pair) <= set(saved)
    duel.click()
    expect(page.locator('[data-contender]')).to_have_count(2)
    assert page.locator('[data-contender]').evaluate_all('els => els.map(e => e.dataset.contender)') == pair


def check_layouts(page, garage, cars):
    page.emulate_media(reduced_motion='reduce')
    for slug in cars:
        garage.add(DRIVER, slug)
    for slug in cars:
        garage.rank(DRIVER, slug, 1)
        page.goto('/dashboard')
        expect(page.locator('[data-hero]')).to_have_attribute('data-hero', slug)
        expect(page.locator('.dl-completion [data-counter]')).to_have_text('100')
        expect(page.locator('.dl-card')).to_have_count(0)
        for width in (1440, 320):
            page.set_viewport_size({'width': width, 'height': 900})
            assert page.locator('[data-hero] .sr-car').evaluate("""car => {
                const box = car.getBoundingClientRect();
                return box.width > 0 && box.height > 0 && box.left >= -1 &&
                    box.right <= innerWidth + 1 && document.documentElement.scrollWidth <= innerWidth;
            }"""), (slug, width)


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app
    from collection import CARS

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                         args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])
            page = browser.new_page(base_url=base, viewport={'width': 1440, 'height': 960})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            check_actions(page, app.extensions['garage'])

            plain = browser.new_page(base_url=base, storage_state=page.context.storage_state(),
                                     java_script_enabled=False, viewport={'width': 390, 'height': 844})
            plain.goto('/dashboard')
            expect(plain.locator('[data-explode]')).to_be_hidden()
            expect(plain.locator('.dl-engine a[href="/engines/w16"]')).to_be_visible()
            plain.locator(f'form[action="/garage/rank/{GT3}"] button').click()
            expect(plain.locator('[data-hero]')).to_have_attribute('data-hero', GT3)
            plain.close()

            check_layouts(page, app.extensions['garage'], CARS)
            assert not errors, errors
            browser.close()
            print('Dashboard checks passed for guest access, saving, ranking, duels, engine views, '
                  'no JavaScript and every dream car on desktop and mobile.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
