"""Run python tests/studio_browser_review.py with Playwright and Chromium."""
import logging
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def timelines(page, stories):
    for slug, story in stories.items():
        page.goto('/time-machine/' + slug)
        for i, entry in enumerate(story['milestones']):
            page.locator('.tm-track a').nth(i).click()
            expect(page.locator('.tm-era.is-active time')).to_have_text(str(entry['year']))
            assert page.locator('.tm-era.is-active img').evaluate('img => img.naturalWidth > 0')
        assert page.evaluate('document.body.scrollWidth <= innerWidth'), slug

    page.goto('/time-machine/ferrari#year-1987')
    active = page.locator('.tm-era.is-active time')
    expect(active).to_have_text('1987')
    page.goto('/time-machine/ferrari#year-2017')
    expect(active).to_have_text('2017')
    page.keyboard.press('ArrowRight')
    expect(active).to_have_text('2021')
    page.locator('.tm-compare').click()
    expect(page.locator('.tm-years')).to_have_text('74 years apart')
    page.locator('.tm-pair select').first.select_option('3')
    expect(page.locator('.tm-years')).to_have_text('4 years apart')
    page.keyboard.press('Escape')
    page.locator('.st-choose summary').click()
    page.locator('.st-options a[href="/time-machine/lotus"]').click()
    page.locator('.tm-track a[href="#year-2025"]').click()
    page.locator('.tm-era.is-active a[href$="/wind-tunnel"]').click()
    expect(page.locator('.st-name h1')).to_contain_text('Emira Turbo SE')
    page.locator('.st-name a').click()
    expect(active).to_have_text('2025')


def studies(page, cars):
    for i, (slug, car) in enumerate(cars.items()):
        page.set_viewport_size({'width': [320, 390, 820, 1360][i % 4], 'height': 850})
        page.goto('/cars/' + slug + '/wind-tunnel')
        expect(page.locator('[data-wind-pause]')).to_have_attribute('aria-label', 'Resume airflow')
        assert page.evaluate('document.body.scrollWidth <= innerWidth'), slug
        canvas = page.locator('[data-wind] canvas')
        views = set()
        for view, wing in [('side', 0), ('overhead', 10), ('rear', 20)]:
            page.locator(f'[data-wind-view="{view}"]').click()
            page.locator(f'[data-wing="{wing}"]').click()
            expect(page.locator('[data-wind]')).to_have_attribute('data-view', view)
            views.add(canvas.evaluate('c => c.toDataURL()'))
        assert len(views) == 3, slug
        page.locator('#wind-speed').press('End')
        expect(page.locator('#wind-output')).to_have_text('320')
        page.locator('#wind-speed').press('Home')
        expect(page.locator('#wind-output')).to_have_text('0')
        page.locator('.st-switch a[href$="/x-ray"]').click()
        expect(page.locator('[data-xray].is-ready:not(.is-playing)')).to_have_count(1)
        assert page.evaluate('document.body.scrollWidth <= innerWidth'), slug
        expect(page.locator('[data-driven]')).to_have_count(2 if car['drive'] == 'All-wheel drive' else 1)
        page.locator('[data-xr-view="exploded"]').press('Enter')
        page.locator('[data-xr-motion]').press('Space')
        expect(page.locator('[data-xray].is-playing.is-exploded')).to_have_count(1)
        for part in ('engine', 'transmission', 'drive', 'brakes', 'suspension'):
            page.locator(f'[data-xr-select="{part}"]').click()
            expect(page.locator(f'[data-xr-info="{part}"]')).to_be_visible()
            expect(page.locator('[data-xr-info]:visible')).to_have_count(1)


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app
    from collection import BRAND_STORIES, CARS
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                         args=['--disable-dev-shm-usage', '--disable-gpu-compositing'])
            page = browser.new_page(base_url=f'http://127.0.0.1:{server.server_port}',
                                    viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
            errors = []
            page.on('pageerror', lambda err: errors.append(str(err)))
            timelines(page, BRAND_STORIES)
            print('All timelines, year links and comparisons passed.')
            studies(page, CARS)
            assert not page.context.cookies()
            assert not errors, errors
            browser.close()
            print('All 24 cars passed in both engineering views.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
