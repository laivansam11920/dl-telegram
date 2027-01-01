import pytest

from dl_bot.plugins.collectors.curl_cffi_dom import CurlCffiDOM


@pytest.mark.unit
def test_parse_image_urls_supports_lazy_loading_attributes_in_priority_order():
    html = """
    <html><body>
      <img data-src="/lazy.webp" data-original="/original.webp" src="/src.webp">
      <img data-original="/original.jpg" src="/src.jpg">
      <img data-lazy-src="/lazy.png" src="/src.png">
      <img data-echo="/echo.gif" src="/src.gif">
      <img src="/plain.avif">
    </body></html>
    """
    urls = CurlCffiDOM.parse_image_urls(html, "https://example.test/gallery/page")
    assert urls == [
        "https://example.test/lazy.webp",
        "https://example.test/original.jpg",
        "https://example.test/lazy.png",
        "https://example.test/echo.gif",
        "https://example.test/plain.avif",
    ]


@pytest.mark.unit
def test_parse_image_urls_ignores_empty_and_data_uri_values():
    html = """
    <img data-src="  " src="data:image/png;base64,AAAA">
    <img data-src="data:image/webp;base64,BBBB" src="/usable.png">
    <img>
    """
    assert CurlCffiDOM.parse_image_urls(html, "https://example.test/") == [
        "https://example.test/usable.png"
    ]


@pytest.mark.unit
def test_parse_image_urls_resolves_absolute_root_relative_and_relative_urls():
    html = """
    <img src="https://cdn.example.test/a.webp">
    <img src="/root/b.webp">
    <img src="relative/c.webp">
    """
    assert CurlCffiDOM.parse_image_urls(
        html, "https://example.test/articles/page.html"
    ) == [
        "https://cdn.example.test/a.webp",
        "https://example.test/root/b.webp",
        "https://example.test/articles/relative/c.webp",
    ]


@pytest.mark.unit
def test_parse_image_urls_deduplicates_resolved_urls_and_preserves_first_seen_order():
    html = '<img src="/a.png"><img src="https://example.test/a.png"><img src="/b.png">'
    assert CurlCffiDOM.parse_image_urls(html, "https://example.test/") == [
        "https://example.test/a.png",
        "https://example.test/b.png",
    ]


@pytest.mark.unit
def test_parse_image_urls_can_limit_search_to_css_container():
    html = """
    <img src="/outside.png">
    <main id="content"><img src="/inside.png"></main>
    """
    assert CurlCffiDOM.parse_image_urls(
        html, "https://example.test/", container_selector="#content"
    ) == ["https://example.test/inside.png"]


@pytest.mark.unit
def test_missing_container_selector_falls_back_to_whole_document():
    html = '<img src="/a.png"><section><img src="/b.png"></section>'
    assert CurlCffiDOM.parse_image_urls(
        html, "https://example.test/", container_selector="#missing"
    ) == ["https://example.test/a.png", "https://example.test/b.png"]


@pytest.mark.unit
def test_parse_image_urls_handles_malformed_or_empty_html():
    assert CurlCffiDOM.parse_image_urls("", "https://example.test/") == []
    # An incomplete, unclosed tag is not guaranteed to be recovered by this parser.
    assert (
        CurlCffiDOM.parse_image_urls("<img src='/a.png'", "https://example.test/") == []
    )


@pytest.mark.unit
def test_get_html_passes_timeout_impersonation_and_optional_referer(monkeypatch):
    from dl_bot.plugins.collectors import curl_cffi_dom as module
    from types import SimpleNamespace

    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return SimpleNamespace(text="<html>ok</html>", raise_for_status=lambda: None)

    monkeypatch.setattr(module.cffi_requests, "get", fake_get)
    html = CurlCffiDOM.get_html(
        "https://example.test",
        impersonate="chrome124",
        timeout=12.5,
        referer="https://referrer.test",
    )
    assert html == "<html>ok</html>"
    assert calls == [
        (
            "https://example.test",
            {
                "headers": {"Referer": "https://referrer.test"},
                "impersonate": "chrome124",
                "timeout": 12.5,
            },
        )
    ]


@pytest.mark.unit
def test_get_html_omits_headers_when_referer_is_not_given(monkeypatch):
    from dl_bot.plugins.collectors import curl_cffi_dom as module
    from types import SimpleNamespace

    captured = {}
    monkeypatch.setattr(
        module.cffi_requests,
        "get",
        lambda url, **kwargs: (
            captured.update(url=url, **kwargs)
            or SimpleNamespace(text="ok", raise_for_status=lambda: None)
        ),
    )
    assert CurlCffiDOM.get_html("https://example.test") == "ok"
    assert captured["headers"] is None


@pytest.mark.unit
def test_get_html_propagates_http_errors(monkeypatch):
    import requests
    from dl_bot.plugins.collectors import curl_cffi_dom as module

    class FailedResponse:
        def raise_for_status(self):
            raise requests.HTTPError("403 Forbidden")

    monkeypatch.setattr(
        module.cffi_requests, "get", lambda *_args, **_kwargs: FailedResponse()
    )
    with pytest.raises(requests.HTTPError):
        CurlCffiDOM.get_html("https://example.test")


@pytest.mark.unit
def test_collector_uses_constructor_options_and_parser(monkeypatch):
    collector = CurlCffiDOM(
        container_selector="#gallery", impersonate="chrome", timeout=8
    )
    monkeypatch.setattr(
        CurlCffiDOM, "get_html", staticmethod(lambda *a, **k: "<html />")
    )
    monkeypatch.setattr(
        CurlCffiDOM,
        "parse_image_urls",
        staticmethod(
            lambda html, base_url, **kwargs: [
                html,
                base_url,
                kwargs["container_selector"],
            ]
        ),
    )
    assert collector.collect_image_urls("https://example.test/") == [
        "<html />",
        "https://example.test/",
        "#gallery",
    ]
