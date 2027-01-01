import pytest

from dl_bot.plugins.filters.ext_filter import ImageExtensionFilter


@pytest.mark.unit
@pytest.mark.parametrize(
    "url",
    [
        "https://cdn.example.test/a.webp",
        "https://cdn.example.test/a.jpg",
        "https://cdn.example.test/a.jpeg",
        "https://cdn.example.test/a.png",
        "https://cdn.example.test/a.gif",
        "https://cdn.example.test/a.avif",
    ],
)
def test_default_filter_accepts_supported_extensions(url):
    accepted, rejected = ImageExtensionFilter().filter_urls([url])
    assert accepted == [url]
    assert rejected == []


@pytest.mark.unit
def test_filter_is_case_insensitive_for_path_extension():
    url = "https://cdn.example.test/photo.JpG"
    accepted, rejected = ImageExtensionFilter().filter_urls([url])
    assert accepted == [url]
    assert rejected == []


@pytest.mark.unit
def test_custom_extensions_are_normalized_with_or_without_dot():
    image_filter = ImageExtensionFilter(["PNG", ".WebP"])
    accepted, rejected = image_filter.filter_urls(
        [
            "https://example.test/a.png",
            "https://example.test/b.webp",
            "https://example.test/c.jpg",
        ]
    )
    assert image_filter.allowed_exts == (".png", ".webp")
    assert accepted == ["https://example.test/a.png", "https://example.test/b.webp"]
    assert rejected == ["https://example.test/c.jpg"]


@pytest.mark.unit
def test_query_string_does_not_break_extension_detection():
    url = "https://cdn.example.test/a.png?width=800&quality=80"
    accepted, rejected = ImageExtensionFilter().filter_urls([url])
    assert accepted == [url]
    assert rejected == []


@pytest.mark.unit
def test_extension_only_in_query_string_is_rejected():
    url = "https://cdn.example.test/image?filename=photo.png"
    accepted, rejected = ImageExtensionFilter().filter_urls([url])
    assert accepted == []
    assert rejected == [url]


@pytest.mark.unit
def test_filter_preserves_input_order_and_does_not_deduplicate():
    first = "https://cdn.example.test/a.png"
    second = "https://cdn.example.test/b.html"
    accepted, rejected = ImageExtensionFilter().filter_urls([first, second, first])
    assert accepted == [first, first]
    assert rejected == [second]


@pytest.mark.unit
def test_empty_input_returns_two_empty_lists():
    assert ImageExtensionFilter().filter_urls([]) == ([], [])
