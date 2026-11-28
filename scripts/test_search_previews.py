"""Browser checks for passage selection; requires Playwright and Chrome."""
import argparse
from pathlib import Path
import unittest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BROWSER = 'C:/Program Files/Google/Chrome/Application/chrome.exe'


class SearchPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = cls.playwright.chromium.launch(executable_path=BROWSER, headless=True)
        cls.addClassCleanup(cls.browser.close)
        cls.page = cls.browser.new_page()
        source = (ROOT / 'themes/beachside/assets/js/search.js').read_text(encoding='utf-8')
        cls.functions = source[source.index('function excerptNode('):source.index('async function loadMore(')]

    def excerpt(self, content, query, fallback='<mark>Fallback</mark> excerpt'):
        return self.page.evaluate('''({source, content, query, fallback}) => {
          const render = new Function(source + '; return queryExcerptNode;')();
          const node = render({content, excerpt: fallback}, query);
          return {text: node.textContent, highlights: Array.from(node.querySelectorAll('mark'), m => m.textContent),
                  unsafe: Boolean(node.querySelector('script, img, iframe'))};
        }''', dict(source=self.functions, content=content, query=query, fallback=fallback))

    def test_exact_phrase_beats_repeated_common_words(self):
        intro = "You're here with us and your questions. " * 30
        content = intro + 'Spend time communing with your heavenly Father each day. ' + 'Closing words. ' * 30
        for query in ('communing with your heavenly Father', '"communing with your heavenly Father"'):
            with self.subTest(query=query):
                result = self.excerpt(content, query)
                self.assertIn('communing with your heavenly Father', result['text'])
                self.assertIn('communing', result['highlights'])
                self.assertIn('Father', result['highlights'])
                self.assertLess(len(result['text'].split()), 45)

    def test_apostrophes_case_and_punctuation(self):
        result = self.excerpt('Intro. ' * 60 + "GOD’S abundant provision in our lives. " + 'End. ' * 60,
                              "God's abundant provision in our lives")
        self.assertIn('GOD’S abundant provision in our lives', result['text'])
        self.assertIn('GOD’S', result['highlights'])

    def test_distinct_terms_beat_repetition_when_no_exact_phrase(self):
        content = 'your with your with. ' * 60 + 'Communing daily with our heavenly Father. ' + 'End. ' * 60
        result = self.excerpt(content, 'communing with your heavenly Father')
        self.assertIn('Communing daily with our heavenly Father', result['text'])

    def test_text_is_never_interpreted_as_html(self):
        result = self.excerpt('Find hope <img src=x onerror=alert(1)> today.', 'find hope')
        self.assertIn('<img', result['text'])
        self.assertFalse(result['unsafe'])

    def test_native_excerpt_for_single_words_browsing_and_stemmed_matches(self):
        for query in ('hope', '', 'provisions abundant'):
            with self.subTest(query=query):
                result = self.excerpt('Provision of blessings.', query)
                self.assertEqual(result['text'], 'Fallback excerpt')
                self.assertEqual(result['highlights'], ['Fallback'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--browser', default=BROWSER)
    options, remaining = parser.parse_known_args()
    BROWSER = options.browser
    unittest.main(argv=[__file__, *remaining])
