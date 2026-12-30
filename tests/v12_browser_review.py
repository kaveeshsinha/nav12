"""Exercise the V12 guide in Chromium against a local Flask development server.

Run with NAV12_TEST_URL=http://127.0.0.1:5000 python tests/v12_browser_review.py.
Playwright is only needed for this browser review.
"""
import os
from playwright.sync_api import expect, sync_playwright


URL = os.getenv('NAV12_TEST_URL', 'http://127.0.0.1:5000').rstrip('/') + '/engines/na-v12'


def check_lesson(page):
    scrub = page.locator('.v12-time input')
    for i, phase in enumerate(['Intake', 'Compression', 'Power', 'Exhaust']):
        step = page.locator(f'[data-stroke="{i}"]')
        step.click()
        expect(step).to_have_attribute('aria-pressed', 'true')
        expect(scrub).to_have_value(str(90 + 180 * i))
        expect(scrub).to_have_attribute('aria-valuetext', f'{phase}, {90 + 180 * i} degrees')
    scrub.press('Home')
    expect(page.locator('[data-angle]')).to_have_text('0°')
    scrub.fill('360')
    expect(page.locator('[data-spark]')).to_have_attribute('opacity', '1')
    expect(page.locator('[data-play="cycle"]')).to_have_accessible_name('Play cycle')


def check_model(page):
    page.goto(URL)
    expect(page.locator('#v12-model')).to_be_visible(timeout=60000)
    play = page.locator('[data-play="engine"]')
    expect(play).to_have_accessible_name('Play engine')
    for view in ('cutaway', 'exploded', 'assembled'):
        page.locator(f'[data-view="{view}"]').click()
        expect(page.locator(f'[data-caption="{view}"]')).to_be_visible()
        expect(page.locator('[data-caption]:visible')).to_have_count(1)
    page.locator('#v12-model').press('ArrowRight')
    page.locator('[data-reset]').click()
    for key, rpm, rate in [('Home', '800', '80'), ('End', '8,500', '850')]:
        page.locator('#v12-rpm').press(key)
        expect(page.locator('[data-revs]')).to_have_text(rpm)
        expect(page.locator('[data-rate]')).to_have_text(rate)
    play.click()
    expect(play).to_have_accessible_name('Pause engine')
    play.click()
    expect(play).to_have_accessible_name('Play engine')
    page.locator('.v12-next').click()
    check_lesson(page)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not page.context.cookies()
    expect(page.locator('.nv-card-link')).to_have_count(3)


def review():
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.getenv('CHROMIUM_PATH'), args=['--enable-unsafe-swiftshader'])
        for width in (1280, 375):
            page = browser.new_page(viewport={'width': width, 'height': 840},
                                    reduced_motion='reduce', has_touch=width < 500)
            page.on('pageerror', lambda error: errors.append(str(error)))
            check_model(page)
            page.close()
        for scripts in (True, False):
            page = browser.new_page(java_script_enabled=scripts, reduced_motion='reduce',
                                    viewport={'width': 320, 'height': 680})
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.add_init_script('HTMLCanvasElement.prototype.getContext = () => null')
            page.goto(URL)
            expect(page.locator('.v12-poster')).to_be_visible()
            expect(page.locator('.v12-controls')).to_be_hidden()
            expect(page.locator('.v12-section')).to_be_visible()
            if scripts:
                check_lesson(page)
            else:
                expect(page.locator('.v12-steps p:visible')).to_have_count(4)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.close()
        browser.close()
    assert not errors, errors
    print('V12 review passed on desktop, phone, without WebGL and without JavaScript.')


if __name__ == '__main__':
    review()
