import pytest

from dl_bot.utils.html.get_html import get_html


@pytest.mark.unit
@pytest.mark.parametrize("url", [None, ""])
def test_get_html_rejects_missing_or_blank_url(url):
    with pytest.raises(ValueError, match="url is undefined"):
        get_html(url)


@pytest.mark.unit
def test_get_html_fetches_text_without_proxy(monkeypatch, fake_response_cls):
    import dl_bot.utils.html.get_html as html_module

    calls = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def get(self, url, **kwargs):
            calls.append((url, kwargs))
            return fake_response_cls(text="<html>body</html>")

    monkeypatch.setattr(html_module.requests, "Session", FakeSession)
    monkeypatch.delenv("HTTPS_PROXY", raising=False)
    monkeypatch.delenv("ALL_PROXY", raising=False)
    assert get_html("https://example.test") == "<html>body</html>"
    assert calls == [("https://example.test", {"proxies": None, "timeout": 20})]


@pytest.mark.unit
def test_get_html_prefers_https_proxy_over_all_proxy(monkeypatch, fake_response_cls):
    import dl_bot.utils.html.get_html as html_module

    captured = {}

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def get(self, url, **kwargs):
            captured.update(url=url, **kwargs)
            return fake_response_cls(text="ok")

    monkeypatch.setattr(html_module.requests, "Session", FakeSession)
    monkeypatch.setenv("HTTPS_PROXY", "http://https-proxy.test:8080")
    monkeypatch.setenv("ALL_PROXY", "http://all-proxy.test:8080")
    assert get_html("https://example.test") == "ok"
    assert captured["proxies"] == {
        "http": "http://https-proxy.test:8080",
        "https": "http://https-proxy.test:8080",
    }


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.xfail(
    strict=False,
    reason="Known input-validation gap: get_html() does not strip/reject whitespace-only URLs.",
)
def test_get_html_rejects_whitespace_only_url_regression():
    with pytest.raises(ValueError, match="url is undefined"):
        get_html("   ")
