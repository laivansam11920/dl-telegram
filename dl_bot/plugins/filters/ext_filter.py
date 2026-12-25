# /plugins/filters/ext_filter.py
from collections.abc import Iterable, Sequence
from urllib.parse import urlparse

from dl_bot.configs import Configs


class ImageExtensionFilter:

    def __init__(self, allowed_exts: Sequence[str] | None = None) -> None:
        raw = allowed_exts if allowed_exts is not None else Configs.DEFAULT_IMAGE_EXTS
        self.allowed_exts: tuple[str, ...] = tuple[str](
            ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in raw
        )

    def filter_urls(self, urls: Iterable[str]) -> tuple[list[str], list[str]]:

        accepted: list[str] = []
        rejected: list[str] = []

        for url in urls:
            path = urlparse(url).path.lower()
            if path.endswith(self.allowed_exts):
                accepted.append(url)
            else:
                rejected.append(url)

        return accepted, rejected
