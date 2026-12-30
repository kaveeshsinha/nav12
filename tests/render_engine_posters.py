"""Render the guide thumbnails from the same 3D scenes that run on the page.

Run from the repository root with Playwright, Chromium and WebGL 2 available.
Provide specific slugs on the command line to refresh a subset.
"""
import base64
import os
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1] / 'static' / 'engine'


def render(url):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),
                                    args=['--enable-unsafe-swiftshader'])
        page = browser.new_page()
        page.goto(url + '/engine-teaser.webp')
        page.evaluate("""async () => {
            const {createScene} = await import('/guide-scene.js');
            const {guideSpec, guideSlugs} = await import('/guide-spec.js');
            document.body.replaceChildren();
            const canvas = document.body.appendChild(document.createElement('canvas'));
            canvas.style.cssText = 'width:1024px;height:768px';
            const context = canvas.getContext('webgl2', {alpha:true, antialias:true});
            if (!context) throw new Error('WebGL 2 is required to render posters');
            window.slugs = guideSlugs;
            window.render = slug => {
                const scene = createScene(canvas, context, guideSpec(slug));
                scene.resize();
                scene.draw(.25, 0, true);
                const poster = canvas.toDataURL('image/webp', .92);
                scene.dispose();
                return poster;
            };
        }""")
        slugs = page.evaluate('window.slugs')
        targets = sys.argv[1:] or slugs
        if any(slug not in slugs for slug in targets):
            raise ValueError(f'Expected guide names from {slugs}')
        out = ROOT / 'posters'
        out.mkdir(exist_ok=True)
        for slug in targets:
            uri = page.evaluate('slug => window.render(slug)', slug)
            assert uri.startswith('data:image/webp;base64,')
            image = base64.b64decode(uri.partition(',')[2])
            if len(image) < 5000:
                raise RuntimeError(f'Unexpectedly small render for {slug}')
            (out / f'{slug}.webp').write_bytes(image)
            print(slug, len(image), flush=True)
        browser.close()


if __name__ == '__main__':
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            render('http://127.0.0.1:' + str(server.server_port))
        finally:
            server.shutdown()
