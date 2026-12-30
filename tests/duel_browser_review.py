"""Run python tests/duel_browser_review.py with Playwright and Chromium.

Set CHROMIUM_PATH to override the Playwright executable. Uses only local SQLite.
"""
import logging
import os
from pathlib import Path
import sys
import threading
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def compare(page, slugs):
    page.goto('/garage/compare?' + urlencode({'car': slugs}, doseq=True))
    expect(page.locator('[data-duel]')).to_be_visible()
    entrants = page.locator('[data-contender]')
    assert entrants.evaluate_all('items => items.map(el => el.dataset.contender)') == list(slugs)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), slugs


def check_replay(page):
    compare(page, ['ferrari-812-superfast', 'bugatti-chiron', 'porsche-911-gt3'])
    page.locator('[data-tab=performance]').press('ArrowRight')
    sprint = page.locator('[data-tab=sprint]')
    expect(sprint).to_be_focused()
    expect(sprint).to_have_attribute('aria-selected', 'true')
    expect(page.locator('[data-panel=sprint]')).to_be_visible()
    clock = page.locator('input[type=range][data-clock]')
    play = page.locator('[data-play]')
    finished = page.locator('[data-lane][data-finished]')

    clock.press('Home')
    play.click()
    expect(clock).not_to_have_value('0')
    play.click()
    paused = clock.input_value()
    assert 0 < float(paused) < 3.4
    page.evaluate('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))')
    expect(clock).to_have_value(paused)

    # At exactly 2.90 s the Ferrari finishes. The Chiron has no verified time.
    clock.fill('2.89')
    expect(finished).to_have_count(0)
    clock.press('ArrowRight')
    expect(finished).to_have_attribute('data-lane', 'ferrari-812-superfast')
    clock.press('End')
    expect(clock).to_have_value('3.4')
    expect(finished).to_have_count(2)
    expect(page.locator('[data-lane=bugatti-chiron][data-finished]')).to_have_count(0)
    page.locator('[data-reset]').click()
    expect(clock).to_have_value('0')
    expect(finished).to_have_count(0)

    compare(page, ['bugatti-chiron', 'mclaren-f1', 'jaguar-e-type'])
    page.locator('[data-tab=sprint]').click()
    assert not play.is_visible() or play.is_disabled()
    expect(finished).to_have_count(0)


def check_layouts(page, slugs):
    page.emulate_media(reduced_motion='reduce')
    for i in range(0, len(slugs), 4):
        page.set_viewport_size({'width': 320 if i % 8 else 390, 'height': 844})
        group = slugs[i:i + 4]
        compare(page, group)
        for name in ['performance', 'sprint', 'engineering', 'specs']:
            page.locator(f'[data-tab="{name}"]').click()
            expect(page.locator(f'[data-panel="{name}"]')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (name, group)
        expect(page.locator('.ms-powertrain')).to_have_count(len(group))
        expect(page.locator('.nv-garage-table thead th')).to_have_count(len(group) + 1)


def check_picker(page):
    compare(page, ['porsche-911-gt3', 'bugatti-chiron'])
    page.locator('[data-edit]').click()
    picker = page.get_by_role('dialog')
    expect(picker).to_be_visible()
    expect(picker.locator('input[name=car]:checked')).to_have_count(2)
    submit = picker.locator('button[type=submit]')
    picker.locator('input[value=bugatti-chiron]').press('Space')
    expect(submit).to_be_disabled()
    for slug in ('lotus-emira-v6-se', 'lotus-emira-turbo-se', 'ferrari-296-gtb'):
        picker.locator(f'input[value="{slug}"]').press('Space')
    expect(submit).to_be_enabled()
    submit.click()
    expect(page.locator('[data-contender]')).to_have_count(4)
    expect(page.locator('[data-contender=bugatti-chiron]')).to_have_count(0)
    expect(page.locator('[data-contender=ferrari-296-gtb]')).to_be_visible()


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
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                        args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])
            page = browser.new_page(base_url=base, viewport={'width': 1440, 'height': 1000})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/signup')
            page.locator('[name=username]').fill('DuelBrowserQA')
            page.locator('[name=password]').fill('Disposable-duel-2026')
            page.locator('.account-form button[type=submit]').click()
            page.wait_for_url(base + '/dashboard')
            for slug in CARS:
                app.extensions['garage'].add('DuelBrowserQA', slug)
            check_replay(page)
            check_layouts(page, list(CARS))
            check_picker(page)
            assert not errors, errors

            plain = browser.new_page(base_url=base, storage_state=page.context.storage_state(),
                                     java_script_enabled=False)
            compare(plain, ['lotus-emira-v6-se', 'lotus-emira-turbo-se'])
            expect(plain.locator('[data-panel]:visible')).to_have_count(4)
            expect(plain.locator('.nv-garage-table')).to_be_visible()
            browser.close()
            print('Duel checks passed for replay, missing times, keyboard, mobile, picker and no JavaScript.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
