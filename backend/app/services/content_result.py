"""Result contract shared by deterministic content analyzers."""
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class ContentInspection:
    status: str
    summary: str
    findings: list
    data: dict | None
    error_message: str | None
    duration_ms: int

def read_artifact(path: Path | None, max_bytes: int) -> str | None:
    if path is None:
        return None
    with path.open('rb') as handle:
        raw = handle.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError('artifact_size_limit')
    return raw.decode('utf-8', errors='strict')

def reference_unavailable():
    return {'status':'unavailable','reason':'not_configured','collectionSize':0}
