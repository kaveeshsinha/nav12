"""Render the complete catalogue locally with Web Audio in Playwright Chromium."""
from itertools import combinations
from math import dist
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cockpit import COCKPITS
from collection import CARS, CYLINDERS


def run():
    assert COCKPITS.keys() == CARS.keys()
    profiles = {slug: dict(idle=c['idle'], limit=c['limit'],
                           cylinders=CYLINDERS[CARS[slug]['engine_layout']])
                for slug, c in COCKPITS.items()}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        page = browser.new_page()
        page.add_script_tag(path=ROOT / 'static/cockpit/engine.js')
        metrics = page.evaluate("""async profiles => {
            const cars = Object.entries(profiles);
            const rate = 48000, seconds = 3.5;
            const ctx = new OfflineAudioContext(2, rate * seconds * cars.length, rate);
            const sound = new EngineSound(ctx, ctx.destination, profiles);
            const counts = [];
            cars.forEach(([slug, spec], i) => {
                const t = seconds * i;
                sound.start(slug, t);
                sound.update(slug, 3500, .57, t + .85);
                sound.update(slug, spec.limit, 1, t + 1.8);
                sound.shift(false, t + 2.05);
                sound.update(slug, spec.limit * .73, .85, t + 2.06);
                sound.update(slug, spec.limit * .7, 0, t + 2.31);
                sound.shift(true, t + 2.48);
                sound.stop(t + 2.8);
                counts.push(sound.voices.size);
            });
            if (Math.max(...counts) > 2) throw Error('Voice cache exceeded the A/B pair');
            const pcm = await ctx.startRendering();
            const left = pcm.getChannelData(0), right = pcm.getChannelData(1);
            sound.dispose();

            return Object.fromEntries(cars.map(([slug, spec], i) => {
                const base = rate * seconds * i;
                let peak = 0, start = 0, tail = 0, stereo = 0;
                for (let j = 0; j < rate * seconds; j++) {
                    const a = left[base+j], b = right[base+j];
                    peak = Math.max(peak, Math.abs(a), Math.abs(b));
                    if (j < rate * .5) start = Math.max(start, Math.abs(a));
                    if (j > rate * 3.35) tail = Math.max(tail, Math.abs(a), Math.abs(b));
                    stereo += (a-b) ** 2;
                }

                // Goertzel energy at successive engine orders over 14 complete
                // four-stroke cycles. Normalise to ignore loudness and phase.
                const rpm = 3500, n = 14 * 120 / rpm * rate;
                const x = left.subarray(base + 1.25 * rate, base + 1.25 * rate + n);
                const power = x.reduce((sum, v) => sum + v*v, 0) / n;
                const tone = Array.from({length:96}, (_, k) => {
                    const coef = 2 * Math.cos(2 * Math.PI * (k+1) * rpm / (120 * rate));
                    let a = 0, b = 0;
                    for (const v of x) [a,b] = [v + coef*a - b, a];
                    return Math.sqrt(2 * (a*a + b*b - coef*a*b) / power) / n;
                });
                return [slug, {peak, start, tail, stereo, power, tone,
                        firing:tone[spec.cylinders-1]}];
            }));
        }""", profiles)
        browser.close()

    for slug, m in metrics.items():
        assert .02 < m['start'] <= m['peak'] < .95, slug
        assert m['tail'] < .0001 and m['stereo'] > 1, slug
        assert .001 < m['power'] < .15 and m['firing'] > .05, slug
    pairs = [(dist(metrics[a]['tone'], metrics[b]['tone']), a, b)
             for a, b in combinations(profiles, 2)]
    assert min(pairs)[0] > .05, min(pairs)
    print(f"{len(metrics)} engine sounds and {len(pairs)} distinct pairs passed at 3,500 RPM. "
          f"Stereo peak {max(m['peak'] for m in metrics.values()):.3f}.")


if __name__ == '__main__':
    run()
