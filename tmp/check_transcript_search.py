from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root / 'public')))
Thread(target=server.serve_forever, daemon=True).start()
origin = f'http://127.0.0.1:{server.server_port}'
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe', headless=True)
        page = browser.new_page()
        page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(origin) else route.abort())
        page.goto(origin + '/search/')
        for query in ["God's abundant provision in our lives", '"God\'s abundant provision in our lives"', 'communing with your heavenly Father']:
            page.locator('input[name=q]').fill(query)
            page.locator('form').evaluate('(form) => form.requestSubmit()')
            page.wait_for_function('!document.querySelector("[data-search-results]").hasAttribute("aria-busy")')
            print(query, '->', page.locator('[role=status]').inner_text())
            links = page.locator('[data-search-results] h2 a')
            found = [{'title': a.inner_text(), 'url': a.get_attribute('href')} for a in links.all()]
            print(found)
            assert any('/messages/saturated/part-2/' in a['url'] for a in found), found
            message = page.locator('[data-search-results] li').filter(has=page.locator('a[href$="/messages/saturated/part-2/"]'))
            preview = message.locator('p').inner_text()
            print('Message preview:', preview)
            assert query.strip('"').lower() in preview.lower(), preview
        page.goto(origin + '/messages/saturated/part-2/')
        page.locator('.message-transcript summary').click()
        box = page.locator('.message-transcript-body')
        print('Transcript box:', box.evaluate('(el) => ({height:el.clientHeight, contentHeight:el.scrollHeight, overflow:getComputedStyle(el).overflowY})'))
        browser.close()
finally:
    server.shutdown()
