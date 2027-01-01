from types import SimpleNamespace

import pytest

from dl_bot.contracts.schemas import CollectorOptions
from dl_bot.plugins.collectors.playwright_dom import (
    NetworkImageTracker,
    PlaywrightDom,
    _merge_urls,
)


@pytest.mark.unit
def test_merge_urls_keeps_dom_order_and_resolves_relative_urls():
    result = _merge_urls(
        "https://example.test/articles/page.html",
        ["/a.png", "b.png", "https://cdn.example.test/c.png"],
        [],
        include_network_tail=False,
    )
    assert result == [
        "https://example.test/a.png",
        "https://example.test/articles/b.png",
        "https://cdn.example.test/c.png",
    ]


@pytest.mark.unit
def test_merge_urls_deduplicates_dom_urls():
    result = _merge_urls(
        "https://example.test/",
        ["/a.png", "https://example.test/a.png"],
        [],
        include_network_tail=False,
    )
    assert result == ["https://example.test/a.png"]


@pytest.mark.unit
def test_merge_urls_appends_network_images_only_when_enabled():
    dom = ["/dom.png"]
    network = ["https://example.test/dom.png", "https://example.test/network.jpg"]
    assert _merge_urls(
        "https://example.test/", dom, network, include_network_tail=False
    ) == ["https://example.test/dom.png"]
    assert _merge_urls(
        "https://example.test/", dom, network, include_network_tail=True
    ) == [
        "https://example.test/dom.png",
        "https://example.test/network.jpg",
    ]


@pytest.mark.unit
def test_network_tracker_keeps_only_image_content_types_and_deduplicates():
    tracker = NetworkImageTracker()
    tracker._on_response(
        SimpleNamespace(headers={"content-type": "image/png"}, url="https://x/a")
    )
    tracker._on_response(
        SimpleNamespace(headers={"content-type": "text/html"}, url="https://x/page")
    )
    tracker._on_response(
        SimpleNamespace(headers={"content-type": "IMAGE/JPEG"}, url="https://x/b")
    )
    tracker._on_response(
        SimpleNamespace(headers={"content-type": "image/png"}, url="https://x/a")
    )
    assert tracker.urls == ["https://x/a", "https://x/b"]


@pytest.mark.unit
def test_collector_rejects_empty_page_url():
    with pytest.raises(ValueError, match="page_url"):
        PlaywrightDom().collect_image_urls("")


class FakePage:
    def __init__(self, dom_urls=None, *, goto_error=None):
        self.dom_urls = dom_urls or []
        self.goto_error = goto_error
        self.callbacks = {}
        self.goto_calls = []
        self.evaluate_calls = []

    def on(self, event, callback):
        self.callbacks[event] = callback

    def goto(self, url, **kwargs):
        self.goto_calls.append((url, kwargs))
        if self.goto_error:
            raise self.goto_error

    def evaluate(self, script, *args):
        self.evaluate_calls.append((script, args))
        if args:
            return self.dom_urls
        return None


class FakeBrowser:
    def __init__(self, page):
        self.page = page
        self.closed = False

    def new_page(self):
        return self.page

    def close(self):
        self.closed = True


class FakePlaywrightContext:
    def __init__(self, browser):
        self.chromium = SimpleNamespace(launch=self._launch)
        self.browser = browser
        self.launch_calls = []

    def _launch(self, **kwargs):
        self.launch_calls.append(kwargs)
        return self.browser

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None


@pytest.mark.unit
def test_collect_image_urls_launches_browser_scrolls_extracts_and_closes(monkeypatch):
    from dl_bot.plugins.collectors import playwright_dom as module

    page = FakePage(["/one.png", "https://cdn.example.test/two.jpg"])
    browser = FakeBrowser(page)
    context = FakePlaywrightContext(browser)
    monkeypatch.setattr(module, "sync_playwright", lambda: context)

    options = CollectorOptions(
        container_selector="#gallery", goto_timeout_ms=4500, headless=False
    )
    result = PlaywrightDom(options).collect_image_urls("https://example.test/page")

    assert result == [
        "https://example.test/one.png",
        "https://cdn.example.test/two.jpg",
    ]
    assert context.launch_calls == [{"headless": False}]
    assert page.goto_calls == [
        (
            "https://example.test/page",
            {"wait_until": "domcontentloaded", "timeout": 4500},
        )
    ]
    assert len(page.evaluate_calls) == 2
    assert page.evaluate_calls[1][1] == ("#gallery",)
    assert browser.closed is True


@pytest.mark.unit
def test_collect_image_urls_can_include_network_tail(monkeypatch):
    from dl_bot.plugins.collectors import playwright_dom as module

    page = FakePage(["/from-dom.png"])
    browser = FakeBrowser(page)
    context = FakePlaywrightContext(browser)
    monkeypatch.setattr(module, "sync_playwright", lambda: context)

    # Simulate a browser response after the collector has attached its listener.
    original_new_page = browser.new_page

    def new_page_with_image_response():
        created = original_new_page()

        def attach_and_emit(event, callback):
            created.callbacks[event] = callback
            callback(
                SimpleNamespace(
                    headers={"content-type": "image/jpeg"},
                    url="https://cdn.test/net.jpg",
                )
            )

        created.on = attach_and_emit
        return created

    browser.new_page = new_page_with_image_response
    options = CollectorOptions(include_network_tail=True)
    result = PlaywrightDom(options).collect_image_urls("https://example.test/")
    assert result == ["https://example.test/from-dom.png", "https://cdn.test/net.jpg"]


@pytest.mark.unit
def test_browser_is_closed_when_navigation_raises(monkeypatch):
    from dl_bot.plugins.collectors import playwright_dom as module

    page = FakePage(goto_error=RuntimeError("navigation failed"))
    browser = FakeBrowser(page)
    context = FakePlaywrightContext(browser)
    monkeypatch.setattr(module, "sync_playwright", lambda: context)

    with pytest.raises(RuntimeError, match="navigation failed"):
        PlaywrightDom().collect_image_urls("https://example.test/")
    assert browser.closed is True
