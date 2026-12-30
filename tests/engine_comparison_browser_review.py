"""Run python tests/engine_comparison_browser_review.py with Playwright and Chromium.

The Flask server uses a private in-memory database. Set CHROMIUM_PATH to
override Playwright's default Chromium executable.
"""
import logging
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def check_models(page):
    # Reduced motion starts paused. The link is shown after both scenes render.
    link = page.get_by_role('button', name='Link rotation')
    expect(link).to_be_visible(timeout=60000)
    expect(page.locator('canvas:visible')).to_have_count(2)
    expect(page.locator('[data-still]:visible')).to_have_count(0)
    expect(page.get_by_role('button', name='Play engines')).to_have_count(2)
    expect(link).to_have_attribute('aria-pressed', 'true')
    page.locator('canvas').first.press('ArrowRight')
    link.click()
    expect(link).to_have_attribute('aria-pressed', 'false')
    page.locator('canvas').last.press('ArrowUp')
    page.locator('canvas').last.press('Home')
    for mode in ('cutaway', 'exploded'):
        button = page.locator(f'[data-view="{mode}"]')
        button.click()
        expect(button).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('[data-view][aria-pressed=true]')).to_have_count(1)

    rpm = page.locator('#ec-rpm')
    for key, value, rates in [('Home', '800', ['106.7', '40']), ('End', '6700', ['893.3', '335'])]:
        rpm.press(key)
        expect(rpm).to_have_value(value)
        expect(page.locator('[data-rate]')).to_have_text(rates)
    page.get_by_role('button', name='Reset comparison').click()
    expect(rpm).to_have_value('3000')
    expect(page.locator('[data-rate]')).to_have_text(['400', '150'])
    expect(link).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('[data-view="assembled"]')).to_have_attribute('aria-pressed', 'true')


def check_cycle(page):
    angle = page.locator('#ec-angle')
    angle.press('Home')
    page.locator('.ec-clock button').click()
    expect(page.get_by_role('button', name='Pause engines')).to_have_count(2)
    expect(angle).not_to_have_value('0', timeout=15000)
    page.locator('.ec-clock button').click()
    expect(page.get_by_role('button', name='Play engines')).to_have_count(2)

    for slug, count in [('w16', 16), ('flat-six', 6)]:
        expect(page.locator(f'[data-banks="{slug}"] [data-phase]')).to_have_count(count)

    def phases(degrees):
        angle.fill(str(degrees))
        expect(page.locator('[data-degrees]')).to_have_text(f'{degrees}°')
        return page.locator('[data-banks] [data-phase]').evaluate_all(
            'lamps => lamps.map(lamp => Number(lamp.dataset.phase))')

    # Avoid the exact stroke boundaries when checking a half-turn advance.
    start = phases(73)
    assert phases(253) == [(phase + 1) % 4 for phase in start]
    assert phases(720) == phases(0)


def check_picker(page):
    """Change the model without losing the view or running beyond the shared range."""
    left = page.locator('[data-pick=left]')
    right = page.locator('[data-pick=right]')
    picker = page.get_by_role('dialog')
    rate = page.locator('[data-rate]')
    rpm = page.locator('#ec-rpm')
    mode = page.locator('[data-view=cutaway]')
    mode.click()
    rpm.press('End')
    left.click()
    expect(picker.locator('[data-choice]')).to_have_count(14)
    expect(picker.locator('[data-choice="flat-six"]')).to_be_disabled()
    page.keyboard.press('Escape')
    expect(left).to_be_focused()
    left.click()
    picker.locator('[data-choice="na-v12"]').click()
    expect(left).to_contain_text('812 Superfast')
    expect(mode).to_have_attribute('aria-pressed', 'true')
    expect(rpm).to_have_attribute('max', '8400')
    expect(rpm).to_have_value('6700')
    expect(rate).to_have_text(['670', '335'])
    expect(page.locator('[data-banks="na-v12"] i')).to_have_count(12)
    right.click()
    picker.locator('[data-choice="twin-turbo-v12"]').click()
    expect(page.locator('.ec-side h2')).to_have_text(['V12', 'V12'])
    expect(page.locator('[data-difference]')).to_contain_text('same number')
    expect(rpm).to_have_value('6500')
    expect(rate).to_have_text(['650', '650'])
    expect(page.locator('canvas:visible')).to_have_count(2)
    assert page.url.endswith('?left=na-v12&right=twin-turbo-v12')
    page.get_by_role('button', name='Swap engines').click()
    expect(right).to_contain_text('812 Superfast')
    page.go_back()
    expect(left).to_contain_text('812 Superfast')
    page.go_forward()
    expect(left).to_contain_text('Vanquish')
    expect(page.locator('canvas:visible')).to_have_count(2)
    page.locator('[data-view=exploded]').click()
    expect(page.locator('.ec-plans a').last).to_have_attribute('href', '/engines/na-v12')


def check_fallback(page):
    page.set_viewport_size({'width': 375, 'height': 800})
    page.add_init_script('HTMLCanvasElement.prototype.getContext = () => null')
    page.reload()
    expect(page.locator('.ec-modes')).to_be_visible()
    expect(page.locator('.ec-link')).to_be_hidden()
    expect(page.locator('canvas:visible')).to_have_count(0)
    for mode in ('cutaway', 'exploded', 'assembled'):
        page.locator(f'[data-view="{mode}"]').click()
        suffix = '' if mode == 'assembled' else '-' + mode
        for slug in ('w16', 'flat-six'):
            image = page.locator(f'[data-engine="{slug}"] [data-still]')
            expect(image).to_be_visible()
            expect(image).to_have_attribute('src', f'/static/engine/posters/{slug}{suffix}.webp')
            image.evaluate('image => image.decode()')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    check_cycle(page)


def check_guide_history(page, base):
    page.goto(base + '/engines/v10')
    page.get_by_role('link', name='Compare this engine').click()
    page.wait_for_url(base + '/garage/compare-engines?left=v10')
    for side, slug in [('left', 'w12'), ('right', 'turbocharged')]:
        page.locator(f'[data-pick="{side}"]').click()
        page.locator(f'[data-choice="{slug}"]').click()
    page.locator('[data-view=exploded]').click()
    for slug in ('w12', 'turbocharged'):
        image = page.locator(f'[data-engine="{slug}"] [data-still]')
        expect(image).to_have_attribute('src', f'/static/engine/posters/{slug}-exploded.webp')
        image.evaluate('image => image.decode()')
    page.reload()
    expect(page.locator('[data-pick=left]')).to_be_visible()
    page.go_back()
    expect(page.locator('[data-engine]').last).to_have_attribute('data-engine', 'flat-six')
    page.go_back()
    expect(page.locator('[data-engine]').first).to_have_attribute('data-engine', 'v10')
    assert page.url.endswith('?left=v10')


def check_native_selector(browser, base, state):
    context = browser.new_context(java_script_enabled=False, storage_state=state)
    page = context.new_page()
    page.goto(base + '/garage/compare-engines')
    page.get_by_label('Left engine').select_option('inline-four')
    page.get_by_label('Right engine').select_option('v8')
    page.get_by_role('button', name='Compare', exact=True).click()
    page.wait_for_url(base + '/garage/compare-engines?left=inline-four&right=v8')
    expect(page.locator('[data-still]:visible')).to_have_count(2)
    expect(page.locator('[data-rate]')).to_have_text(['100', '200'])
    context.close()


def run():
    os.environ.update(DATABASE_URL='sqlite:///:memory:', APP_ENV='development')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),
                                         args=['--enable-unsafe-swiftshader', '--disable-gpu-compositing'])
            page = browser.new_page(viewport={'width': 1280, 'height': 850}, reduced_motion='reduce')
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + '/signup')
            page.locator('[name=username]').fill('EngineComparisonQA')
            page.locator('[name=password]').fill('Disposable-comparison-2026')
            page.locator('.account-form button[type=submit]').click()
            page.wait_for_url(base + '/dashboard')
            page.goto(base + '/garage')
            page.get_by_role('link', name='Compare engines').click()
            page.wait_for_url(base + '/garage/compare-engines')
            check_models(page)
            check_cycle(page)
            page.set_viewport_size({'width': 390, 'height': 844})
            page.locator('[data-view="exploded"]').click()
            expect(page.locator('canvas:visible')).to_have_count(2)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            check_picker(page)
            page.goto(base + '/garage/compare-engines')
            check_fallback(page)
            check_guide_history(page, base)
            check_native_selector(browser, base, page.context.storage_state())
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()
    print('Engine comparison passed on desktop, mobile, without WebGL and without JavaScript.')


if __name__ == '__main__':
    run()
