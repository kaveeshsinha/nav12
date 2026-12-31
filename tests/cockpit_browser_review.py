"""Run with Playwright and Chromium against the local, temporary Flask server."""
import logging
import os
import re
from pathlib import Path
import sys
import threading

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def drive(page):
    controls = page.locator
    expect(controls('[data-tel-action="replay"]')).to_be_disabled()
    expect(controls('[data-ci-value="gear"]')).to_have_text('N')
    controls('[data-start]').click()
    expect(controls('[data-start]')).to_have_text('Stop engine')
    controls('[data-camera=out]').click()
    expect(controls('.cp-exterior')).to_have_attribute('aria-hidden', 'false')
    assert controls('.cp-exterior').evaluate('el => el.getBoundingClientRect().width > 0')
    controls('[data-camera=in]').click()
    page.keyboard.down('ArrowUp')
    try:
        expect(controls('[data-hud=speed]')).to_have_text(re.compile(r'^[2-9][0-9]$|^[1-9][0-9]{2}$'), timeout=15000)
        expect(controls('[data-tel-value=throttle]')).to_have_text('100%')
    finally:
        page.keyboard.up('ArrowUp')
    # The shifter on the wheel and the transmission buttons share controls.
    controls('[data-paddle="1"] .ci-blade').click()
    expect(controls('[data-auto] span')).to_have_text('Manual')
    expect(controls('[data-ci-value=gear]')).to_have_text('2')
    page.keyboard.down('ArrowDown')
    try:
        expect(controls('[data-tel-value=brake]')).to_have_text('100%')
        expect(controls('[data-hud=speed]')).to_have_text('0')
    finally:
        page.keyboard.up('ArrowDown')
    page.keyboard.press('ArrowLeft')
    expect(controls('[data-ci-value=gear]')).to_have_text('1')
    controls('[data-auto]').click()
    expect(controls('[data-auto] span')).to_have_text('Auto')


def replay(page):
    controls = page.locator
    controls('[data-tel-action=replay]').click()
    expect(controls('[data-tel-state]')).to_have_text('Replay')
    expect(controls('[data-start]')).to_be_hidden()
    controls('[data-tel-plot]').click()
    expect(controls('[data-hold]')).to_have_text('Play')
    slider = controls('[data-tel-scrub]')
    assert 480 <= int(slider.input_value()) <= 520
    assert slider.input_value() == controls('[data-review]').input_value()
    for name in ('speed', 'gear', 'rpm'):
        assert controls(f'[data-hud={name}]').inner_text() == controls(f'[data-tel-value={name}]').inner_text()
    slider.press('End')
    expect(controls('[data-review]')).to_have_value('1000')
    slider.press('ArrowLeft')
    controls('[data-tel-action=toggle]').click()
    expect(slider).to_have_value('1000')
    expect(controls('[data-tel-action=toggle]')).to_have_attribute('aria-label', 'Play replay')
    controls('[data-tel-action=toggle]').click()
    expect(controls('[data-hold]')).to_have_text('Pause')
    controls('[data-tel-action=live]').click()
    expect(controls('[data-tel-state]')).to_have_text('Live')
    controls('[data-start]').click()
    expect(controls('[data-ci-value=gear]')).to_have_text('N')
    expect(controls('[data-tel-action=replay]')).to_be_enabled()


def sound(page):
    controls = page.locator
    controls('[data-mute]').click()
    controls('[data-side=A]').click()
    expect(controls('[data-listening]')).to_have_text('Muted')
    controls('[data-unmute]').click()
    expect(controls('[data-trace]')).to_contain_text('Ferrari')
    expect(controls('[data-frequency]')).to_have_text('3,500')
    controls('[data-side=B]').click()
    expect(controls('[data-trace]')).to_contain_text('Bugatti')
    expect(controls('[data-frequency]')).to_have_text('3,500')
    controls('[data-voice=B]').select_option('porsche-911-gt3')
    expect(controls('[data-trace]')).to_contain_text('Porsche')
    controls('#cp-test-rpm').press('End')
    expect(controls('[data-frequency]')).to_have_text('8,900')
    # Duplicate selections swap the channels. Bringing the Chiron back clamps both.
    controls('[data-voice=A]').select_option('porsche-911-gt3')
    expect(controls('[data-voice=B]')).to_have_value('ferrari-812-superfast')
    controls('[data-voice=B]').select_option('bugatti-chiron')
    expect(controls('[data-frequency]')).to_have_text('6,700')
    # Same-marque rivals must keep distinct voices, with the lower limit shared.
    controls('[data-voice=A]').select_option('ferrari-296-gtb')
    controls('[data-voice=B]').select_option('ferrari-812-superfast')
    controls('#cp-test-rpm').press('End')
    expect(controls('[data-frequency]')).to_have_text('8,500')
    expect(controls('[data-trace]')).to_contain_text('812 Superfast')
    controls('[data-side=A]').click()
    expect(controls('[data-trace]')).to_contain_text('296 GTB')
    expect(controls('[data-frequency]')).to_have_text('8,500')
    controls('[data-compare]').click()
    expect(controls('[data-start]')).to_have_text('Start engine')
    expect(controls('[data-frequency]')).to_have_text('0')


def synthesis(page):
    # At 3,500 rpm the firing frequency of a four-stroke engine is
    # cylinders * 3,500 / 120 Hz. Check the energy in the rendered PCM.
    result = page.evaluate("""async () => {
        const rate = 48000;
        const ctx = new OfflineAudioContext(2, 4 * rate, rate);
        const audio = new EngineSound(ctx);
        const cars = ['ferrari-812-superfast', 'bugatti-chiron', 'porsche-911-gt3'];
        cars.forEach((car, i) => audio.update(car, 3500, .57, i));
        audio.stop(3);
        const buffer = await ctx.startRendering();
        const x = buffer.getChannelData(0);
        let peak = 0, tail = 0;
        for (let i = 0; i < x.length; i++) {
            peak = Math.max(peak, Math.abs(x[i]));
            if (i > 3.8 * rate) tail = Math.max(tail, Math.abs(x[i]));
        }
        const energy = (start, cylinders) => {
            let re = 0, im = 0;
            for (let j = 0; j < .6 * rate; j++) {
                const phase = 2 * Math.PI * cylinders * 3500 / 120 * j / rate;
                const sample = x[start * rate + 12000 + j];
                re += sample * Math.cos(phase);
                im += sample * Math.sin(phase);
            }
            return (re * re + im * im) / (rate * rate);
        };
        audio.dispose();
        return {peak, tail, energy: [12, 16, 6].map((cyl, i) => energy(i, cyl))};
    }""")
    assert 0 < result['peak'] < 1 and result['tail'] < .0001, result
    assert min(result['energy']) > .000001, result


def selector(page):
    page.locator('[data-picker]').click()
    search = page.get_by_role('searchbox')
    search.fill('missing model')
    expect(page.locator('.cp-empty')).to_be_visible()
    search.fill('Huracan')
    expect(page.locator('.cp-models a:visible')).to_have_count(1)
    search.fill('W16')
    expect(page.locator('.cp-models a:visible')).to_have_count(2)
    search.fill('812')
    search.press('Escape')
    page.keyboard.press('Escape')
    expect(page.locator('#cp-cars')).to_be_hidden()
    page.locator('.cp-step').first.click()
    expect(page.locator('[data-car]')).to_have_attribute('data-car', 'jaguar-e-type')
    page.locator('.cp-step').last.click()
    expect(page.locator('[data-car]')).to_have_attribute('data-car', 'ferrari-812-superfast')


def phones(page):
    page.emulate_media(reduced_motion='reduce')
    for width, brand in [(390, 'bugatti'), (320, 'porsche'), (820, 'ferrari')]:
        page.set_viewport_size(dict(width=width, height=844))
        page.locator('[data-picker]').click()
        assert page.locator('#cp-cars').evaluate('el => el.scrollWidth <= el.clientWidth')
        page.locator(f'.cp-models a[href^="/cars/{brand}-"]').first.click()
        expect(page.locator('[data-cockpit]')).to_have_attribute('data-cockpit', brand)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.evaluate('Array.from(document.images).every(img => img.loading === "lazy" || img.naturalWidth > 0)')
        gas = page.locator('[data-pedal=throttle]')
        gas.hover()
        page.mouse.down()
        try:
            expect(page.locator('[data-tel-value=throttle]')).to_have_text('100%')
            page.mouse.move(1, 1)
        finally:
            page.mouse.up()
        expect(gas).to_have_attribute('aria-pressed', 'false')
        expect(page.locator('[data-tel-value=throttle]')).to_have_text('0%')
        page.locator('[data-start]').click()


def fleet(page):
    from cockpit import COCKPITS

    controls = page.locator
    for index, slug in enumerate(COCKPITS):
        width = (320, 390, 820, 1360)[index % 4]
        page.set_viewport_size(dict(width=width, height=860))
        page.goto(f'/cars/{slug}/cockpit')
        expect(controls('[data-car]')).to_have_attribute('data-car', slug)
        expect(controls('.cp-cluster')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), slug
        expect(controls('[data-voice=A]')).to_have_value(slug)
        assert controls('[data-voice=B]').input_value() != slug
        controls('[data-start]').click()
        expect(controls('[data-ci-value=rpm]').first).to_have_text(re.compile(r'^[1-9]'))
        controls('[data-shift="1"]').click()
        expect(controls('[data-ci-value=gear]').first).to_have_text('2')
        expect(controls('[data-hud=gear]')).to_have_text('2')
        controls('[data-tel-action=replay]').click()
        expect(controls('[data-tel-state]')).to_have_text('Replay')
        controls('[data-tel-scrub]').press('End')
        expect(controls('[data-tel-value=gear]')).to_have_text('2')
        controls('[data-tel-action=live]').click()
        controls('[data-start]').click()
        controls('[data-side=A]').click()
        expect(controls('[data-frequency]')).to_have_text('3,500')
        name = controls('[data-voice=A] option:checked').get_attribute('data-name')
        expect(controls('[data-trace]')).to_contain_text(name)
        controls('[data-compare]').click()
        expect(controls('[data-frequency]')).to_have_text('0')


def run():
    os.environ.update(APP_ENV='development', DATABASE_URL='sqlite:///:memory:')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import app
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),
                                         args=['--disable-dev-shm-usage', '--disable-gpu-compositing'])
            page = browser.new_page(base_url=f'http://127.0.0.1:{server.server_port}',
                                    viewport={'width': 1280, 'height': 768})
            errors = []
            page.on('pageerror', lambda err: errors.append(str(err)))
            page.goto('/cockpit')
            for test in (drive, replay, sound, synthesis, selector, phones, fleet):
                test(page)
                print(test.__name__, 'passed', flush=True)
            assert not page.context.cookies()
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        app.extensions['accounts'].close()


if __name__ == '__main__':
    run()
