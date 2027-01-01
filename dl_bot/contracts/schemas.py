from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class CollectorOptions:
    container_selector: str = "body"
    include_network_tail: bool = False
    goto_timeout_ms: int = 30000
    headless: bool = True


@dataclass(frozen=True)
class ExportResult:
    url: str
    path: Optional[Path]
    ok: bool
    status_code: Optional[int] = None
    error: Optional[str] = None


@dataclass
class InboundMessage:
    update_id: int
    chat_id: str
    text: str


@dataclass
class ImageCheckResult:
    path: Path
    ok: bool
    reason: str = ""
    has_alpha: bool = False
    width_pt: float = 0.0
    height_pt: float = 0.0
