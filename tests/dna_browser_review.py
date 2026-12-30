"""Run python tests/dna_browser_review.py with Playwright and Chromium.

CHROMIUM_PATH optionally overrides the executable. Uses an in-memory local database.
"""
import logging
import os
from pathlib import Path
import sys
import threading
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


PROFILE = '/garage/driver-dna'
SAVE = f'form[action="{PROFILE}/save"] button[type="submit"]'
DRIVER = 'DNABrowserQA'
FERRARI = dict(road='coast', priority='exclusivity', engine='revs', style='elegant', dream='touring')
BUGATTI = dict(road='autobahn', priority='acceleration', engine='turbo', style='futuristic', dream='speed')
CHIRON = 'bugatti-chiron'
SUPERFAST = 'ferrari-812-superfast'


def check_signup(page, garage):
    result = '/find-your-drive?' + urlencode(FERRARI)
    page.goto(result)
    expect(page.locator('[data-winner]')).to_have_attribute('data-winner', SUPERFAST)
    expect(page.locator(SAVE)).to_have_count(0)
    assert not page.context.cookies(), 'Public results started a session'
    page.locator('main a[href^="/login?next="]').click()
    assert parse_qs(urlsplit(page.url).query)['next'] == [result]
    page.locator('.nv-auth-tab[href^="/signup"]').click()
    expect(page.locator('.account-form [name=next]')).to_have_value(result)
    page.locator('[name=username]').fill(DRIVER)
    page.locator('[name=password]').fill('Disposable-DNA-2026')
    page.locator('.account-form button[type=submit]').click()
    expect(page).to_have_url(result)
    assert garage.load_dna(DRIVER) is None, 'Sign-up alone must not save quiz answers'
    page.locator(SAVE).click()
    expect(page).to_have_url(PROFILE)
    expect(page.locator('[data-profile]')).to_have_attribute('data-profile', SUPERFAST)
    expect(page.locator('[data-points]')).to_have_text('98')
    expect(page.locator('.dn-heart')).to_have_attribute('data-comparison', 'empty')
    assert garage.load_dna(DRIVER) == FERRARI
    assert not garage.list_slugs(DRIVER)


def check_radar(page):
    expect(page.locator('.dn-axis')).to_have_count(6)
    expect(page.locator('.dn-point')).to_have_count(6)
    handling = page.locator('.dn-axis[data-axis="1"]')
    handling.click()
    expect(handling).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('.dn-point.is-active')).to_have_count(1)
    expect(page.locator('.dn-point').nth(1)).to_have_class('dn-point is-active')
    expect(page.locator('.dn-trait[open]')).to_have_id('trait-2')
    expect(page.locator('#trait-2 p')).to_be_visible()
    page.locator('#trait-3 summary').press('Enter')
    expect(page.locator('.dn-trait[open]')).to_have_id('trait-3')
    expect(handling).to_have_attribute('aria-pressed', 'false')
    expect(page.locator('.dn-axis[data-axis="2"]')).to_have_attribute('aria-pressed', 'true')


def check_update(page, garage):
    garage.add(DRIVER, CHIRON)
    page.reload()
    expect(page.locator('.dn-heart')).to_have_attribute('data-comparison', 'split')
    before = page.locator('.dn-shape').get_attribute('points')
    page.set_viewport_size({'width': 320, 'height': 844})
    page.emulate_media(reduced_motion='reduce')
    page.locator('.dn-edit').click()
    for value in FERRARI.values():
        expect(page.locator('#pick-' + value)).to_be_checked()
    for key, value in BUGATTI.items():
        page.locator(f'label[for="pick-{value}"]').click()
        page.locator('[data-submit]' if key == 'dream' else '[data-next]').click()
    expect(page.locator('[data-winner]')).to_have_attribute('data-winner', CHIRON)
    assert garage.load_dna(DRIVER) == FERRARI, 'A retake must wait for explicit confirmation'
    page.locator(SAVE).click()
    expect(page.locator('[data-profile]')).to_have_attribute('data-profile', CHIRON)
    expect(page.locator('.dn-heart')).to_have_attribute('data-comparison', 'perfect')
    assert page.locator('.dn-shape').get_attribute('points') != before
    assert garage.load_dna(DRIVER) == BUGATTI
    assert garage.list_slugs(DRIVER) == [CHIRON]


def check_layouts(page, garage, cars):
    page.emulate_media(reduced_motion='reduce')
    for slug in cars:
        garage.add(DRIVER, slug)
    for slug in cars:
        garage.rank(DRIVER, slug, 1)
        page.goto(PROFILE)
        perfect = slug == CHIRON
        expect(page.locator('.dn-heart')).to_have_attribute('data-comparison', 'perfect' if perfect else 'split')
        links = page.locator('.dn-side, .dn-perfect').evaluate_all('els => els.map(el => el.pathname)')
        assert links == (['/cars/' + CHIRON] if perfect else ['/cars/' + slug, '/cars/' + CHIRON]), slug
        for width in (1440, 320):
            page.set_viewport_size({'width': width, 'height': 844})
            assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('.dn .sr-car, .dn .dn-axis')].every(el => {
                    const box = el.getBoundingClientRect();
                    return box.width > 0 && box.height > 0 && box.left >= -1 && box.right <= innerWidth + 1;
                })"""), (slug, width)


def check_no_script(page, garage):
    saved = garage.list_slugs(DRIVER)
    page.goto(PROFILE)
    expect(page.locator('.dn-axis:disabled')).to_have_count(6)
    page.locator('#trait-2 summary').click()
    expect(page.locator('#trait-2 p')).to_be_visible()
    page.locator('.dn-manage > summary').click()
    page.locator('.dn-manage form summary').click()
    assert garage.load_dna(DRIVER) == BUGATTI
    page.locator('.dn-manage button[type=submit]').click()
    expect(page.locator('[data-profile]')).to_have_attribute('data-profile', 'empty')
    expect(page.locator('.dn-traits')).to_have_count(0)
    assert garage.load_dna(DRIVER) is None
    assert garage.list_slugs(DRIVER) == saved


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app
    from collection import CARS

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    garage = app.extensions['garage']
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                         args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])
            errors = []
            page = browser.new_page(base_url=base, viewport={'width': 1440, 'height': 960})
            page.on('pageerror', lambda error: errors.append(str(error)))
            check_signup(page, garage)
            check_radar(page)
            check_update(page, garage)
            check_layouts(page, garage, CARS)
            plain = browser.new_page(base_url=base, storage_state=page.context.storage_state(),
                                     java_script_enabled=False, viewport={'width': 320, 'height': 844})
            check_no_script(plain, garage)
            assert not errors, errors
            browser.close()
            print(f'Driver DNA passed on desktop and mobile with {len(CARS)} garage leaders, '
                  'including signup, saving, radar controls, editing and no-script deletion.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
