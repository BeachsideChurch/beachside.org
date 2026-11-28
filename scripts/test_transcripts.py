"""Build isolated Hugo pages to verify local, optional message captions."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TranscriptTests(unittest.TestCase):
    def test_rendering_and_absent_files(self):
        with tempfile.TemporaryDirectory(prefix='beachside-transcripts-') as directory:
            site = Path(directory)
            partials = site / 'layouts/partials'
            partials.mkdir(parents=True)
            shutil.copyfile(ROOT / 'themes/beachside/layouts/partials/message-transcript.html',
                            partials / 'message-transcript.html')
            layout = site / 'layouts/_default'
            layout.mkdir()
            (layout / 'single.html').write_text(
                '<main data-pagefind-body>{{ partial "message-transcript.html" . }}</main>',
                encoding='utf-8')
            (site / 'hugo.toml').write_text('baseURL = "https://example.org/"\n', encoding='utf-8')
            captions = site / 'static/transcripts/messages'
            captions.mkdir(parents=True)
            (captions / 'sample.vtt').write_text(
                '\ufeffWEBVTT\n\nNOTE hidden metadata\n\n'
                'cue-id\n00:01.000 --> 00:04.000 align:start\n'
                '<v Speaker>Distinctive hope &amp; faith</v>\nContinued line.\n\n'
                '00:04.000 --> 00:05.000\n&lt;script&gt;alert(1)&lt;/script&gt;\n',
                encoding='utf-8')
            (captions / 'sample.srt').write_bytes(
                b'1\r\n00:00:01,000 --> 00:00:03,000\r\nSRT caption text.\r\n\r\n'
                b'2\r\n00:00:04,000 --> 00:00:06,000\r\nSecond caption.\r\n')
            (captions / 'empty.vtt').write_text('WEBVTT\n\n', encoding='utf-8')
            (captions / 'bad.vtt').write_text('Unstructured text', encoding='utf-8')
            (captions / 'wrong.txt').write_text('Plain text', encoding='utf-8')
            cases = {
                'vtt': '/transcripts/messages/sample.vtt',
                'srt': '/transcripts/messages/sample.srt',
                'absent': None, 'blank': '',
                'missing': '/transcripts/messages/missing.vtt',
                'empty': '/transcripts/messages/empty.vtt',
                'bad': '/transcripts/messages/bad.vtt',
                'wrong': '/transcripts/messages/wrong.txt',
                'remote': 'https://example.org/captions.vtt',
                'traversal': '/transcripts/messages/../sample.vtt',
            }
            content = site / 'content/messages'
            content.mkdir(parents=True)
            for name, transcript in cases.items():
                field = '' if transcript is None else f'transcript: "{transcript}"\n'
                (content / f'{name}.md').write_text(
                    f'---\ntitle: {name}\n{field}---\n', encoding='utf-8')
            # A series landing page can itself be the first message.
            series = content / 'series'
            series.mkdir()
            (series / '_index.md').write_text(
                '---\ntitle: Series\ntranscript: /transcripts/messages/sample.vtt\n---\n',
                encoding='utf-8')
            (layout / 'list.html').write_text(
                '{{ partial "message-transcript.html" . }}', encoding='utf-8')
            result = subprocess.run(['hugo', '--source', str(site)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for name in cases:
                html = (site / f'public/messages/{name}/index.html').read_text(encoding='utf-8')
                with self.subTest(name=name):
                    self.assertEqual('<details class="message-transcript">' in html,
                                     name in ('vtt', 'srt'))
                    if name not in ('vtt', 'srt'):
                        self.assertNotIn('<summary', html)
                        self.assertNotIn('Download transcript', html)
            html = (site / 'public/messages/vtt/index.html').read_text(encoding='utf-8')
            self.assertIn('Distinctive hope &amp; faith Continued line.', html)
            self.assertIn('data-pagefind-weight="0.2"', html)
            self.assertNotIn('<script>', html)
            self.assertIn('&lt;script&gt;', html)
            self.assertNotIn('hidden metadata', html)
            self.assertNotIn('align:start', html)
            self.assertIn('download', html)
            srt = (site / 'public/messages/srt/index.html').read_text(encoding='utf-8')
            self.assertIn('Second caption.', srt)
            self.assertIn('<summary', (site / 'public/messages/series/index.html').read_text())
            self.assertTrue((site / 'public/transcripts/messages/sample.vtt').exists())


if __name__ == '__main__':
    unittest.main()
