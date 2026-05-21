import json
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from app.adapters import get_playbook_store
from portal_shared.config import get_settings
from portal_shared.models import EvidenceItem, Playbook, PlaybookStep
from portal_shared.observability import instrument_fastapi, setup_observability
from portal_shared.ports import PlaybookStorePort

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Knowledge Base Service", version="0.1.0")
instrument_fastapi(app, settings)

DATA_DIR = Path(__file__).parent / "data"
_playbook_store: PlaybookStorePort | None = None
_evidence_templates: list[dict] = []
_source_maps: dict[str, dict] = {
    "AUTH_TIMEOUT:AuthService": {"source_file": "TokenValidator.java", "source_line": 142},
    "DB_CONN_REFUSED:DataLayer": {"source_file": "ConnectionPool.java", "source_line": 67},
}


def _load_data() -> None:
    global _playbook_store, _evidence_templates
    _playbook_store = get_playbook_store(DATA_DIR)
    _evidence_templates = json.loads((DATA_DIR / "evidence_templates.json").read_text())


@app.on_event("startup")
async def startup() -> None:
    _load_data()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "knowledge-base"}


@app.get("/api/v1/playbooks", response_model=list[Playbook])
async def list_playbooks() -> list[Playbook]:
    assert _playbook_store is not None
    return _playbook_store.list_playbooks()


@app.get("/api/v1/playbooks/match")
async def match_playbook(
    error_code: Optional[str] = Query(None),
    module: Optional[str] = Query(None),
    signature_hash: Optional[str] = Query(None),
    error_id: Optional[str] = Query(None),
) -> Optional[Playbook]:
    assert _playbook_store is not None
    return _playbook_store.match_playbook(
        error_code=error_code,
        module=module,
        signature_hash=signature_hash,
        error_id=error_id,
    )


@app.get("/api/v1/evidence-templates")
async def get_evidence_template(error_code: Optional[str] = Query(None)) -> list[EvidenceItem]:
    for tmpl in _evidence_templates:
        if error_code and error_code in tmpl.get("error_codes", []):
            return [EvidenceItem(**item) for item in tmpl["items"]]
    return [
        EvidenceItem(
            type="log",
            channel="Application",
            provider="MyApp",
            hours=24,
            reason="General application logs for unknown failure",
            priority=1,
        )
    ]


@app.get("/api/v1/source-maps/resolve")
async def resolve_source_map(
    error_code: Optional[str] = None,
    module: Optional[str] = None,
) -> dict[str, Any]:
    key = f"{error_code}:{module}"
    if key in _source_maps:
        return _source_maps[key]
    raise HTTPException(404, "Source map not found")


class PlaybookCreate(BaseModel):
    playbook_id: str
    title: str
    root_cause: str
    steps: list[PlaybookStep]
    error_codes: list[str] = []
    modules: list[str] = []


@app.post("/api/v1/playbooks")
async def create_playbook(body: PlaybookCreate) -> dict[str, str]:
    entry = body.model_dump()
    _playbooks.append(entry)
    return {"playbook_id": body.playbook_id}
