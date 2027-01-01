from __future__ import annotations

from urllib.parse import urljoin
from typing import Optional

from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests

from dl_bot.contracts.types import HTML

_IMG_ATTRS: tuple[str, ...] = (
    "data-src",
    "data-original",
    "data-lazy-src",
    "data-echo",
    "src",
)


class CurlCffiDOM:
    def __init__(
        self,
        *,
        container_selector: str | None = None,
        impersonate: str = "chrome124",
        timeout: float = 20.0,
    ) -> None:
        self.container_selector = container_selector
        self.impersonate = impersonate
        self.timeout = timeout

    @staticmethod
    def get_html(
        page_url: str,
        *,
        impersonate: str = "chrome124",
        timeout: float = 20.0,
        referer: str | None = None,
    ) -> HTML:

        headers = {"Referer": referer} if referer else None
        resp = cffi_requests.get(
            page_url,
            headers=headers,
            impersonate=impersonate,
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.text

    @staticmethod
    def _pick_img_raw_url(img_tag) -> str:
        for attr in _IMG_ATTRS:
            val = img_tag.get(attr)
            if isinstance(val, list):
                val = val[0] if val else ""
            if not isinstance(val, str):
                continue
            cleaned = val.strip()
            if not cleaned or cleaned.startswith("data:"):
                continue
            return cleaned
        return ""

    @staticmethod
    def parse_image_urls(
        html: HTML,
        base_url: str,
        *,
        container_selector: Optional[str] = None,
    ) -> list[str]:

        soup = BeautifulSoup(html, "html.parser")
        root = soup.select_one(container_selector) if container_selector else soup
        if root is None:
            root = soup

        urls: list[str] = []
        seen: set[str] = set()

        for img in root.find_all("img"):
            raw = CurlCffiDOM._pick_img_raw_url(img)
            if not raw:
                continue
            full_url = urljoin(base_url, raw)
            if full_url not in seen:
                seen.add(full_url)
                urls.append(full_url)

        return urls

    def collect_image_urls(self, page_url: str) -> list[str]:
        html = self.get_html(
            page_url,
            impersonate=self.impersonate,
            timeout=self.timeout,
        )
        return self.parse_image_urls(
            html,
            page_url,
            container_selector=self.container_selector,
        )
