"""Run python tests/drive_browser_review.py with Playwright and Chromium.

CHROMIUM_PATH optionally overrides the browser executable. Uses a local SQLite app.
"""
import logging
import os
from pathlib import Path
import sys
import threading
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


QUIZ = '/find-your-drive'
QUESTIONS = ('road', 'priority', 'engine', 'style', 'dream')
FERRARI = ('coast', 'exclusivity', 'revs', 'elegant', 'touring')
PORSCHE = ('track', 'handling', 'revs', 'understated', 'trackday')
BUGATTI = ('autobahn', 'acceleration', 'turbo', 'futuristic', 'speed')


def check_result(page, answers, winner):
    expect(page.locator('[data-winner]')).to_have_attribute('data-winner', winner)
    assert parse_qs(urlsplit(page.url).query) == {k: [v] for k, v in zip(QUESTIONS, answers)}
    page.wait_for_function('document.documentElement.scrollWidth <= innerWidth', timeout=5000)
    assert not page.context.cookies(), 'Anonymous quiz set a cookie'


def check_quiz(page, width, answers, winner):
    page.set_viewport_size({'width': width, 'height': 844})
    page.emulate_media(reduced_motion='reduce' if width < 500 else 'no-preference')
    page.goto(QUIZ)
    groups = page.locator('[data-quiz] fieldset')
    expect(groups).to_have_count(5)
    for step, choice in enumerate(answers):
        expect(groups.nth(step)).to_be_visible()
        expect(page.locator('[data-quiz] fieldset:visible')).to_have_count(1)
        page.wait_for_function('document.documentElement.scrollWidth <= innerWidth', timeout=5000)
        advance = page.locator('[data-submit]' if step == 4 else '[data-next]')
        expect(advance).to_be_disabled()
        if choice == 'coast':
            # Select the coast road using the native radio group's arrow keys.
            page.locator('#pick-track').press('ArrowRight')
        else:
            page.locator(f'label[for="pick-{choice}"]').click()
        expect(page.locator(f'#pick-{choice}')).to_be_checked()
        expect(advance).to_be_enabled()
        if step == 1:
            page.locator('[data-back]').click()
            expect(groups.first).to_be_visible()
            expect(page.locator(f'#pick-{answers[0]}')).to_be_checked()
            advance.press('Enter')
            expect(groups.nth(step)).to_be_visible()
            expect(page.locator(f'#pick-{choice}')).to_be_checked()
        advance.click()
    check_result(page, answers, winner)
    page.locator('[data-edit]').click()
    for choice in answers:
        expect(page.locator(f'#pick-{choice}')).to_be_checked()
    page.go_back()
    expect(page.locator('[data-winner]')).to_have_attribute('data-winner', winner)
    page.locator('[data-retake]').click()
    expect(groups.first).to_be_visible()
    expect(page.locator('[data-quiz] input:checked')).to_have_count(0)
    expect(page.locator('[data-next]')).to_be_disabled()


def check_rapid_navigation(page):
    page.emulate_media(reduced_motion='no-preference')
    page.goto(QUIZ)
    page.locator('label[for="pick-coast"]').click()
    # Two clicks in one frame can cancel the first transition before it paints.
    page.locator('[data-next]').evaluate('(button) => { button.click(); button.click(); }')
    expect(page.locator('[data-step="priority"]')).to_be_visible()
    expect(page.locator('[data-next]')).to_be_disabled()
    page.locator('[data-back]').click()
    expect(page.locator('[data-step="road"]')).to_be_visible()
    expect(page.locator('#pick-coast')).to_be_checked()


def check_no_script(page):
    page.goto(QUIZ)
    expect(page.locator('[data-quiz] fieldset:visible')).to_have_count(5)
    for choice in PORSCHE:
        page.locator(f'label[for="pick-{choice}"]').click()
        expect(page.locator(f'#pick-{choice}')).to_be_checked()
    page.locator('[data-submit]').click()
    check_result(page, PORSCHE, 'porsche-911-gt3')


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                         args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'])
            errors = []
            page = browser.new_page(base_url=base)
            page.on('pageerror', lambda error: errors.append(str(error)))
            check_quiz(page, 1440, FERRARI, 'ferrari-812-superfast')
            check_quiz(page, 390, BUGATTI, 'bugatti-chiron')
            check_quiz(page, 320, PORSCHE, 'porsche-911-gt3')
            check_rapid_navigation(page)
            assert not errors, errors
            plain = browser.new_page(base_url=base, java_script_enabled=False,
                                     viewport={'width': 390, 'height': 844})
            check_no_script(plain)
            browser.close()
            print('Drive quiz passed on desktop and mobile, including keyboard, editing, '
                  'retakes, reduced motion and no JavaScript.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
