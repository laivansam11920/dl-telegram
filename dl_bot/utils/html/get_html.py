import os
import requests
from typing import Optional

from dl_bot.contracts.types import HTML

__all__ = ["get_html"]


def get_html(url: Optional[str]) -> HTML:

    if not url or url is None:
        raise ValueError("url is undefined")

    proxy_url = os.getenv("HTTPS_PROXY") or os.getenv("ALL_PROXY")
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

    with requests.Session() as s:
        r = s.get(url, proxies=proxies, timeout=20)
        r.raise_for_status()
        return r.text
