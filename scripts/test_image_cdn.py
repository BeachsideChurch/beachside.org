"""Build real site templates with CDN enabled and disabled, without external APIs."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse, unquote

ROOT = Path(__file__).resolve().parents[1]


class Images(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.images = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            self.images.append(dict(attrs))


class ImageCDNTests(unittest.TestCase):
    def test_site_builds(self):
        with tempfile.TemporaryDirectory(prefix='beachside-image-cdn-') as folder:
            site = Path(folder)
            for name in ['layouts', 'themes', 'content', 'data']:
                shutil.copytree(ROOT / name, site / name)
            for name in ['assets', 'static']:
                shutil.copytree(ROOT / name, site / name)
            shutil.copy(ROOT / 'hugo.toml', site / 'hugo.toml')
            # Live event API availability is covered separately in test_events.py.
            override = site / 'layouts/partials/church-center/events.html'
            override.parent.mkdir(parents=True, exist_ok=True)
            override.write_text('{{ return slice }}')
            bundle = site / 'content/messages/2000-01-cdn-bundle'
            bundle.mkdir(parents=True)
            image_name = 'Series Art.PNG'
            shutil.copy(next((ROOT / 'static').rglob('*.png')), bundle / image_name)
            (bundle / '_index.md').write_text('---\ntitle: CDN Bundle\nseries: CDN Bundle\nslug: cdn-bundle\nlayout: series\ndate: 2099-01-01\nimage: Series Art.PNG\nvideo_url: ""\n---\n')
            for name, reference in [('relative', image_name), ('legacy', '/images/messages/' + image_name),
                                    ('absolute', '/messages/cdn-bundle/Series%20Art.PNG')]:
                (bundle / f'{name}.md').write_text(f'---\ntitle: {name}\nslug: {name}\ndate: 2000-01-01\nimage: "{reference}"\n---\n')
            for enabled in [False, True]:
                env = dict(os.environ, HUGO_PARAMS_NETLIFYIMAGECDN=str(enabled).lower())
                result = subprocess.run(['hugo', '--source', folder, '--minify', '--buildFuture'],
                                        env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                home = (site / 'public/index.html').read_text()
                self.assertIn('>CDN Bundle</h2>', home)
                self.assertIn('>View series</a>', home)
                self.assertNotIn('class="home-play"', home)
                images = Images(home).images
                self.assertGreater(len(images), 5)
                for image in images:
                    src = image['src']
                    if image.get('class') == 'brand-logo':
                        self.assertEqual(src, '/images/brand/logo-light.png')
                        self.assertNotIn('srcset', image)
                        continue
                    if enabled:
                        self.assertTrue(src.startswith('/.netlify/images?'), src)
                        query = parse_qs(urlparse(src).query)
                        self.assertEqual(query['q'], ['80'])
                        is_message = unquote(query['url'][0]).startswith(('/messages/', '/images/messages/'))
                        self.assertEqual(query.get('fm'), ['jpg'] if is_message else None)
                        self.assertTrue((site / 'public' / unquote(query['url'][0]).lstrip('/')).is_file(), query['url'][0])
                        self.assertIn('srcset', image)
                        self.assertNotIn('ZgotmplZ', home)
                        for candidate in image['srcset'].split(', '):
                            url, width = candidate.rsplit(' ', 1)
                            self.assertEqual(parse_qs(urlparse(url).query)['w'], [width[:-1]])
                            self.assertEqual(parse_qs(urlparse(url).query).get('fm'), query.get('fm'))
                    else:
                        self.assertNotIn('/.netlify/images', src)
                        self.assertNotIn('srcset', image)
                page = (site / 'public/visit/index.html').read_text()
                self.assertEqual('/.netlify/images?' in page, enabled)
                archive = (site / 'public/messages/index.html').read_text(encoding='utf-8')
                artwork = [i for i in Images(archive).images if (i.get('alt') or '').endswith(' artwork')]
                self.assertGreaterEqual(len(artwork), 3)
                self.assertEqual(artwork[0]['alt'], 'CDN Bundle artwork')
                self.assertEqual(artwork[0]['loading'], 'eager')
                self.assertEqual(artwork[0]['fetchpriority'], 'high')
                self.assertEqual(artwork[1]['loading'], 'eager')
                self.assertEqual(artwork[1]['fetchpriority'], 'low')
                for image in artwork[2:]:
                    self.assertEqual(image['loading'], 'lazy')
                    self.assertNotIn('fetchpriority', image)
                for name in ['relative', 'legacy', 'absolute']:
                    message = (site / f'public/messages/cdn-bundle/{name}/index.html').read_text()
                    hero = next(i for i in Images(message).images if i.get('class') == 'message-hero-image')
                    if enabled:
                        self.assertEqual(parse_qs(urlparse(hero['src']).query)['fm'], ['jpg'])
                    source = parse_qs(urlparse(hero['src']).query)['url'][0] if enabled else hero['src']
                    self.assertEqual(unquote(source), '/messages/cdn-bundle/' + image_name)
                    self.assertTrue((site / 'public' / unquote(source).lstrip('/')).is_file())
                    self.assertIn('https://beachside.org/messages/cdn-bundle/Series%20Art.PNG', message)
                archives = (site / 'public/messages').rglob('index.html')
                card = next(i for file in archives for i in Images(file.read_text(encoding='utf-8')).images
                            if i.get('alt') == 'CDN Bundle artwork')
                source = parse_qs(urlparse(card['src']).query)['url'][0] if enabled else card['src']
                if enabled:
                    self.assertEqual(parse_qs(urlparse(card['src']).query)['fm'], ['jpg'])
                self.assertEqual(unquote(source), '/messages/cdn-bundle/' + image_name)


if __name__ == '__main__':
    unittest.main()
