"""Run python tests/ux_browser_review.py with Playwright and a disposable SQLite app.

CHROMIUM_PATH may override Playwright's Chromium executable.
"""
import logging
import os
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


DRIVER = 'CatalogueBrowserQA'
TURBO = 'porsche-911-turbo-s'
GT3 = 'porsche-911-gt3'
RESULTS = '/collection?q=Porsche&engine=flat-six'
RETURN = f'{RESULTS}#save-{TURBO}'


def check_guest_return(page, signup):
    page.goto(RESULTS)
    expect(page.locator('.nv-card')).to_have_count(2)
    assert not page.context.cookies(), 'Guest browsing started a session'
    page.locator(f'#car-{TURBO} .nv-favourite-cta a').tap()
    expect(page.locator('.account-form [name=next]')).to_have_value(RETURN)
    if signup:
        page.locator('.nv-auth-tab[href^="/signup"]').tap()
        expect(page.locator('.account-form [name=next]')).to_have_value(RETURN)
    expect(page.locator('.nv-auth-choice strong')).to_have_text('911 Turbo S')
    expect(page.locator('.account-form button[type=submit]')).to_be_in_viewport()
    page.locator('[name=username]').fill(DRIVER)
    page.locator('[name=password]').fill('Disposable-UX-Review')
    page.locator('.account-form button[type=submit]').tap()
    expect(page).to_have_url(RETURN)
    expect(page.locator('#search-cars')).to_have_value('Porsche')
    expect(page.locator('#engine-filter')).to_have_value('flat-six')
    button = page.locator(f'#car-{TURBO} .nv-favourite-form button')
    expect(button).to_be_in_viewport(ratio=0.95)
    expect(button).to_be_focused()


def check_favourites(page, garage):
    count = page.locator('.nv-garage-count')
    notice = page.locator('[data-garage-toast]')
    undo = notice.locator('button').filter(has_text='Undo')
    origin = page.evaluate('performance.timeOrigin')
    expect(count).to_have_text('0')
    assert not garage.list_slugs(DRIVER), 'Signing up must not save a car automatically'

    # A failed request must not announce success or prevent a retry.
    page.route(f'**/garage/add/{TURBO}', lambda route: route.fulfill(status=503), times=1)
    button = page.locator(f'#save-{TURBO}')
    button.tap()
    expect(notice).to_contain_text('Update unconfirmed')
    expect(undo).to_be_hidden()
    expect(button).to_have_attribute('aria-pressed', 'false')
    expect(count).to_have_text('0')

    def toggle(slug, saved, ranking, reverse=False):
        form = page.locator(f'#car-{slug} .nv-favourite-form')
        # Playwright may scroll the target into view before tapping. Start
        # measuring at the actual touch, after the browser has positioned it.
        target = undo if reverse else form.locator('button')
        target.evaluate("""button => button.addEventListener('pointerdown',
            () => { window.scrollAtTap = scrollY; }, {once: true})""")
        target.tap()
        action = 'remove' if saved else 'add'
        expect(form).to_have_attribute('action', f'/garage/{action}/{slug}')
        expect(form.locator('button')).to_have_attribute('aria-pressed', 'true' if saved else 'false')
        expect(count).to_have_text(str(len(ranking)))
        if not reverse:
            expect(undo).to_be_in_viewport()
            expect(notice).to_contain_text('911 Turbo S' if slug == TURBO else '911 GT3')
        assert garage.list_slugs(DRIVER) == ranking
        assert page.evaluate('performance.timeOrigin') == origin, 'A favourite reloaded the page'
        assert page.evaluate('Math.abs(scrollY - window.scrollAtTap) <= 1'), 'Saving lost the scroll position'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    toggle(TURBO, True, [TURBO])
    toggle(TURBO, False, [], reverse=True)
    toggle(TURBO, True, [TURBO])
    toggle(GT3, True, [TURBO, GT3])
    toggle(TURBO, False, [GT3])
    toggle(TURBO, True, [TURBO, GT3], reverse=True)
    page.locator(f'#car-{TURBO} .nv-card-link').tap()
    page.get_by_role('link', name='Results', exact=True).tap()
    expect(page).to_have_url(f'{RESULTS}#car-{TURBO}')
    expect(page.locator(f'#car-{TURBO} h3')).to_be_in_viewport()
    expect(page.locator('.nv-card form[action^="/garage/remove/"]')).to_have_count(2)


def check_profile(page):
    header = page.locator('.site-header')
    profile = header.locator('summary').filter(has_text='Profile')
    dashboard = header.get_by_role('link', name='Dashboard', exact=True)
    profile.press('Enter')
    expect(dashboard).to_be_visible()
    expect(header.locator('a[href="/account/security"]')).to_be_visible()
    expect(header.locator('form[action="/logout"] button')).to_be_visible()
    page.keyboard.press('Tab')
    expect(dashboard).to_be_focused()
    page.keyboard.press('Escape')
    expect(dashboard).to_be_hidden()
    expect(profile).to_be_focused()


def check_catalogue_motion(page, reduced):
    # Inspect the actual captured pair on Chromium, including the return trip.
    page.add_init_script("""addEventListener('pagereveal', event => {
        const view = event.viewTransition;
        window.motionPair = view?.ready.then(() => {
            const names = document.getAnimations().map(animation => animation.effect?.pseudoElement);
            const shared = ['old','new'].every(state =>
                names.includes('::view-transition-' + state + '(nv-car)'));
            return view.finished.then(() => shared);
        }, () => false);
    })""")

    def check_transition():
        paired = page.evaluate("""new Promise(resolve =>
            requestAnimationFrame(() => resolve(window.motionPair)))""")
        if reduced:
            assert not paired, 'Reduced motion should disable the shared transition'
        elif page.evaluate("'onpagereveal' in window && 'navigation' in window"):
            assert paired, f'No shared photograph during navigation to {page.url}'

    # The Revuelto also appears much further down in the grid. Pair the
    # visible hero and keep access to it independent of motion preferences.
    page.goto('/collection')
    page.locator('.nv-cover .nv-text-link').tap()
    expect(page).to_have_url('/cars/lamborghini-revuelto')
    check_transition()

    slug = 'ferrari-812-superfast'
    origin = '/brands/ferrari#car-' + slug
    page.goto(origin)
    card = page.locator('#car-' + slug)
    card.locator('.ms-angle:visible').tap()
    expect(page).to_have_url('/cars/' + slug)
    check_transition()
    page.locator('.sf-hero .nv-path-line a[href^="/brands/"]').tap()
    expect(page).to_have_url(origin)
    check_transition()
    expect(card.locator('h3')).to_be_in_viewport()


def check_without_script(browser, base, state):
    page = browser.new_page(base_url=base, storage_state=state, java_script_enabled=False,
                            viewport={'width': 320, 'height': 750})
    page.goto(RESULTS)
    form = page.locator(f'#car-{GT3} .nv-favourite-form')
    form.locator('button').click()
    expect(form).to_have_attribute('action', f'/garage/add/{GT3}')
    expect(page.locator('#search-cars')).to_have_value('Porsche')
    expect(page.locator('.nv-garage-count')).to_have_text('1')
    page.locator('.site-header summary').click()
    expect(page.locator('.site-header form[action="/logout"] button')).to_be_visible()
    page.close()


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app

    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
            for signup in (True, False):
                page = browser.new_page(base_url=base, viewport={'width': 390, 'height': 844},
                                        is_mobile=True, has_touch=True,
                                        reduced_motion='reduce' if signup else 'no-preference')
                page.on('pageerror', lambda error: errors.append(str(error)))
                check_guest_return(page, signup)
                if signup:
                    check_favourites(page, app.extensions['garage'])
                else:
                    expect(page.locator('.nv-garage-count')).to_have_text('2')
                    check_without_script(browser, base, page.context.storage_state())
                check_profile(page)
                check_catalogue_motion(page, reduced=signup)
                page.close()
            browser.close()
        assert not errors, errors
        print('Passed mobile auth return, saving, undo, ranking, results, Profile keyboard, catalogue and brand transitions, reduced motion and no-script checks.')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
