from pathlib import Path
import requests
from typing import Optional

from dl_bot.contracts.schemas import ExportResult
from dl_bot.utils.app.logger import console


class HttpFileExporter:
    def __init__(
        self,
        timeout: float = 15.0,
        session: Optional[requests.Session] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        self.timeout = timeout
        self._owns_session = session is None
        self.session = session or requests.Session()
        if user_agent:
            self.session.headers.setdefault("User-Agent", user_agent)

    def download(
        self,
        url: str,
        out: str | Path,
        referer: Optional[str] = None,
    ) -> Path:
        headers = {"Referer": referer} if referer else {}
        resp = self.session.get(url, headers=headers, timeout=self.timeout)
        resp.raise_for_status()

        dest = Path(out)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        return dest

    def try_download(
        self,
        url: str,
        out: str | Path,
        referer: Optional[str] = None,
    ) -> ExportResult:
        try:
            saved = self.download(url, out=out, referer=referer)
            console.info(f"Saved: {out}")
            return ExportResult(url=url, path=saved, ok=True)
        except requests.RequestException as exc:
            code = exc.response.status_code if exc.response is not None else None
            console.warning(f"Fail: {url} -> {str(exc)}")
            return ExportResult(
                url=url,
                path=None,
                ok=False,
                status_code=code,
                error=str(exc),
            )

    def close(self) -> None:
        if self._owns_session:
            self.session.close()
