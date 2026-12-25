# /plugins/collectors/playwright_dom.py

from typing import Optional
from urllib.parse import urljoin
from playwright.sync_api import Page, Response, sync_playwright

from dl_bot.contracts.schemas import CollectorOptions
from dl_bot.contracts.types import JS

__all__ = ["PlaywrightDom"]

SCROLL_SCRIPT: JS = """async () => {
    const step = Math.max(400, Math.floor(window.innerHeight * 0.8));
    for (let y = 0; y < document.body.scrollHeight; y += step) {
        window.scrollTo(0, y);
        await new Promise((r) => setTimeout(r, 120));
    }
    window.scrollTo(0, 0);
}"""

EXTRACT_DOM_SCRIPT: JS = """(selector) => {
    const root = document.querySelector(selector) || document;
    const attrs = ['currentSrc', 'data-dl_bot', 'data-original', 'data-lazy-dl_bot', 'dl_bot'];
    const out = [];

    for (const img of root.querySelectorAll('img')) {
        let picked = '';
        for (const attr of attrs) {
            const val = (attr === 'currentSrc' ? img.currentSrc : img.getAttribute(attr)) || '';
            const trimmed = val.trim();
            if (!trimmed || trimmed.startsWith('data:')) continue;
            if (attr === 'currentSrc' && (img.dataset.dl_bot || img.dataset.original)) {
                continue;
            }
            picked = trimmed;
            break;
        }
        if (picked) out.push(picked);
    }
    return out;
}"""


class NetworkImageTracker:
    def __init__(self) -> None:
        self.urls: list[str] = []
        self._seen: set[str] = set()

    def attach(self, page: Page) -> None:
        page.on("response", self._on_response)

    def _on_response(self, resp: Response) -> None:
        ct = resp.headers.get("content-type", "").lower()
        if ct.startswith("image/") and resp.url not in self._seen:
            self._seen.add(resp.url)
            self.urls.append(resp.url)


def _merge_urls(
    base_url: str,
    dom_urls: list[str],
    network_urls: list[str],
    *,
    include_network_tail: bool,
) -> list[str]:

    ordered: list[str] = []
    seen: set[str] = set()

    for raw in dom_urls:
        full_url = urljoin(base_url, raw)
        if full_url not in seen:
            seen.add(full_url)
            ordered.append(full_url)

    if include_network_tail:
        for net_url in network_urls:
            if net_url not in seen:
                seen.add(net_url)
                ordered.append(net_url)

    return ordered


class PlaywrightDom:

    def __init__(self, options: Optional[CollectorOptions] = None) -> None:
        self.options = options or CollectorOptions()

    @staticmethod
    def _scroll_lazy_images(page: Page) -> None:
        page.evaluate(SCROLL_SCRIPT)

    @staticmethod
    def _extract_dom_urls(page: Page, selector: str) -> list[str]:
        return page.evaluate(EXTRACT_DOM_SCRIPT, selector)

    def collect_image_urls(
        self,
        page_url: Optional[str],
        *,
        container_selector: Optional[str] = None,
        include_network_tail: Optional[bool] = None,
    ) -> list[str]:

        if not page_url:
            raise ValueError("page_url is non-existent")

        selector = container_selector or self.options.container_selector
        include_tail = (
            self.options.include_network_tail
            if include_network_tail is None
            else include_network_tail
        )

        tracker = NetworkImageTracker()

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=self.options.headless)
            try:
                page = browser.new_page()
                tracker.attach(page)
                page.goto(
                    page_url,
                    wait_until="domcontentloaded",
                    timeout=self.options.goto_timeout_ms,
                )
                self._scroll_lazy_images(page)
                dom_urls = self._extract_dom_urls(page, selector)
            finally:
                browser.close()

        return _merge_urls(
            page_url,
            dom_urls,
            tracker.urls,
            include_network_tail=include_tail,
        )
