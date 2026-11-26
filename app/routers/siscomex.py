import os
import json
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import NCM_TABLE_FILE, BUNDLED_NCM_FILE

router = APIRouter(prefix="/api/ncm-catalog", tags=["Catálogo Siscomex"])
ncm_cache: List[Dict[str, str]] = []

class NcmImportPayload(BaseModel):
    content: Dict[str, Any]

def load_ncm_catalog() -> List[Dict[str, str]]:
    global ncm_cache
    if ncm_cache:
        return ncm_cache

    target_file = NCM_TABLE_FILE if os.path.exists(NCM_TABLE_FILE) else BUNDLED_NCM_FILE
    if not os.path.exists(target_file):
        return []

    try:
        with open(target_file, "r", encoding="utf-8") as f:
            raw = json.load(f)
        items = raw.get("Nomenclaturas", [])
        ncm_cache = [
            {
                "codigo": item["Codigo"],
                "digits": "".join(filter(str.isdigit, item["Codigo"])),
                "descricao": item["Descricao"],
            }
            for item in items
            if len("".join(filter(str.isdigit, item.get("Codigo", "")))) == 8
        ]
        return ncm_cache
    except Exception:
        return []

@router.post("/import")
def import_ncm_catalog(payload: NcmImportPayload):
    global ncm_cache
    if "Nomenclaturas" not in payload.content:
        raise HTTPException(
            status_code=400,
            detail="Arquivo JSON inválido. Esperado formato oficial do Siscomex ('Nomenclaturas').",
        )
    try:
        with open(NCM_TABLE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload.content, f, ensure_ascii=False)
        ncm_cache = []
        catalog = load_ncm_catalog()
        return {"status": "imported", "total_ncms": len(catalog)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao salvar tabela NCM: {str(e)}")

@router.get("/search")
def search_ncm_catalog(chapters: str = "", q: str = "", limit: int = 1000):
    catalog = load_ncm_catalog()
    if not catalog:
        return {"loaded": False, "total": 0, "showing": 0, "items": []}

    chapter_list = [c.strip() for c in chapters.split(",") if c.strip()]
    query = q.strip().lower()

    matched = []
    for item in catalog:
        if chapter_list and item["digits"][:2] not in chapter_list:
            continue
        if query and (
            query not in item["descricao"].lower()
            and query not in item["digits"]
            and query not in item["codigo"]
        ):
            continue
        matched.append(item)

    return {
        "loaded": True,
        "total": len(matched),
        "showing": min(len(matched), limit),
        "items": matched[:limit],
    }
