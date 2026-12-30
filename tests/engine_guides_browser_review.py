"""Exercise the engine guides in Chromium against a local Flask development server.

Run with NAV12_TEST_URL=http://127.0.0.1:5000 python tests/engine_guides_browser_review.py.
Playwright is only needed for this browser review.
"""
import json
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


URL = os.getenv('NAV12_TEST_URL', 'http://127.0.0.1:5000').rstrip('/') + '/engines/'
STORIES = json.loads((Path(__file__).resolve().parents[1] / 'catalogue/engine_stories.json').read_text())


def check_lesson(page):
    scrub = page.locator('.eg-time input')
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
    pistons = page.locator('.eg-banks button')
    pistons.first.click()
    expect(pistons.first).to_have_attribute('aria-pressed', 'true')
    expect(page.locator('.eg-banks [aria-pressed=true]')).to_have_count(1)
    expect(page.locator('[data-play="cycle"]')).to_have_accessible_name('Play cycle')


def check_model(page, slug):
    page.goto(URL + slug)
    expect(page.locator('#eg-model')).to_be_visible(timeout=60000)
    play = page.locator('[data-play="engine"]')
    expect(play).to_have_accessible_name('Play engine')
    for view in ('cutaway', 'exploded', 'assembled'):
        page.locator(f'[data-view="{view}"]').click()
        expect(page.locator(f'[data-caption="{view}"]')).to_be_visible()
        expect(page.locator('[data-caption]:visible')).to_have_count(1)
    page.locator('#eg-model').press('ArrowRight')
    page.locator('[data-reset]').click()
    count = page.locator('.eg-banks button').count()
    for key, rpm in [('Home', 800), ('End', STORIES[slug]['rpm'])]:
        page.locator('#eg-rpm').press(key)
        expect(page.locator('[data-revs]')).to_have_text(f'{rpm:,}')
        actual = float(page.locator('[data-rate]').inner_text())
        assert abs(actual - rpm * count / 120) <= .05
    play.click()
    expect(play).to_have_accessible_name('Pause engine')
    play.click()
    expect(play).to_have_accessible_name('Play engine')
    page.locator('.eg-next').click()
    check_lesson(page)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not page.context.cookies()
    assert page.locator('.nv-card-link').count() > 0


def review():
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.getenv('CHROMIUM_PATH'), args=['--enable-unsafe-swiftshader', '--disable-gpu-compositing'])
        for i, slug in enumerate(STORIES):
            width = 375 if i % 2 else 1280
            page = browser.new_page(viewport={'width': width, 'height': 840},
                                    reduced_motion='reduce', has_touch=width < 500)
            page.on('pageerror', lambda error: errors.append(str(error)))
            check_model(page, slug)
            print(slug, width, flush=True)
            page.close()
        for scripts in (True, False):
            page = browser.new_page(java_script_enabled=scripts, reduced_motion='reduce',
                                    viewport={'width': 320, 'height': 680})
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.add_init_script('HTMLCanvasElement.prototype.getContext = () => null')
            page.goto(URL + ('flat-six' if scripts else 'w16'))
            expect(page.locator('.eg-poster')).to_be_visible()
            expect(page.locator('.eg-controls')).to_be_hidden()
            expect(page.locator('.eg-section')).to_be_visible()
            if scripts:
                check_lesson(page)
            else:
                expect(page.locator('.eg-steps p:visible')).to_have_count(4)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.close()
        browser.close()
    assert not errors, errors
    print('Engine guide review passed on desktop, phone, without WebGL and without JavaScript.')


if __name__ == '__main__':
    review()
