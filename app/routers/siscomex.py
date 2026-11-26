import os
import re
import json
import unicodedata
from typing import Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import NCM_TABLE_FILE, BUNDLED_NCM_FILE
from app.fiscal_compiler import compilar_fontes_para_json

router = APIRouter(prefix="/api/ncm-catalog", tags=["Base Fiscal Inteligente"])
_base_cache: Dict[str, Any] = {}


class NcmImportPayload(BaseModel):
    content: Dict[str, Any]


def _norm(txt: str) -> str:
    nfkd = unicodedata.normalize("NFKD", txt or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def load_base_fiscal() -> Dict[str, Any]:
    global _base_cache
    if _base_cache:
        return _base_cache

    target = NCM_TABLE_FILE if os.path.exists(NCM_TABLE_FILE) else BUNDLED_NCM_FILE
    if not os.path.exists(target):
        return {}

    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "ncms" in data:
            _base_cache = data
        return _base_cache
    except Exception:
        return {}


@router.post("/import")
def import_base_fiscal(payload: NcmImportPayload):
    global _base_cache
    if "ncms" not in payload.content:
        raise HTTPException(
            status_code=400,
            detail="Arquivo inválido. Envie o 'base_fiscal_ncm.json' gerado pelo compilador fiscal.",
        )
    try:
        with open(NCM_TABLE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload.content, f, ensure_ascii=False, separators=(",", ":"))
        _base_cache = payload.content
        return {"status": "imported", "total_ncms": len(payload.content.get("ncms", {}))}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao salvar base fiscal: {str(e)}")


@router.get("/search")
def search_ncm_catalog(chapters: str = "", q: str = "", limit: int = 80):
    base = load_base_fiscal()
    ncms_map = base.get("ncms", {})
    if not ncms_map:
        return {"loaded": False, "total": 0, "showing": 0, "items": []}

    chapter_list = [c.strip() for c in chapters.split(",") if c.strip()]
    query_norm = _norm(q.strip())
    palavras = [
        (p[:-1] if len(p) >= 5 and p.endswith("s") else p)
        for p in re.findall(r"[a-z0-9]+", query_norm)
        if len(p) >= 3
    ]

    scored = []
    for ncm, item in ncms_map.items():
        if chapter_list and ncm[:2] not in chapter_list:
            continue

        codigo_fmt = f"{ncm[:4]}.{ncm[4:6]}.{ncm[6:]}"
        d_norm = item.get("d_norm", "")

        if not palavras:
            scored.append((0, ncm, codigo_fmt, item))
            continue

        if query_norm in ncm or query_norm in codigo_fmt:
            scored.append((200, ncm, codigo_fmt, item))
            continue

        score = 100 if query_norm in d_norm else 0
        hits = sum(1 for p in palavras if p in d_norm)
        if hits == 0:
            continue

        score += hits * 35
        if len(palavras) > 1 and hits == len(palavras):
            score += 120
        scored.append((score, ncm, codigo_fmt, item))

    scored.sort(key=lambda x: (-x[0], x[1]))
    items_out = []
    for _, ncm, codigo_fmt, item in scored[:limit]:
        items_out.append({
            "codigo": codigo_fmt,
            "digits": ncm,
            "descricao": item.get("d_rev") or item.get("d_curta", ""),
            "descricao_curta": item.get("d_curta", ""),
            "ipi": item.get("ipi", 0),
            "ibpt": item.get("ibpt", {}),
            "lc214": item.get("lc214", {}),
            "ex_tipi": item.get("ex_tipi", {}),
        })

    return {
        "loaded": True,
        "versao_ibpt": base.get("versao_ibpt", ""),
        "total": len(scored),
        "showing": len(items_out),
        "items": items_out,
    }


@router.get("/consultor-duvida")
def consultor_duvida(q: str = "", ncm: str = "", limit: int = 12):
    base = load_base_fiscal()
    ncms_map = base.get("ncms", {})
    if not ncms_map:
        return {"resultados": []}

    ncm_digs = re.sub(r"\D", "", ncm)
    q_norm = _norm(q.strip())
    palavras = [
        (p[:-1] if len(p) >= 5 and p.endswith("s") else p)
        for p in re.findall(r"[a-z0-9]+", q_norm)
        if len(p) >= 3
    ]

    resultados = []
    posicoes_vistas = set()

    for code, item in ncms_map.items():
        if ncm_digs and not code.startswith(ncm_digs[:8]):
            continue

        nesh = item.get("nesh", "")
        oma = item.get("oma", "")
        d_rev = item.get("d_rev", "")
        texto_full = _norm(f"{d_rev} {nesh} {oma}")

        if palavras and not all(p in texto_full for p in palavras):
            continue

        pos = code[:4]
        chave = code if ncm_digs else pos
        if chave in posicoes_vistas:
            continue
        posicoes_vistas.add(chave)

        lc = item.get("lc214", {})
        resultados.append({
            "ncm": code,
            "posicao": pos,
            "descricao_curta": item.get("d_curta", ""),
            "descricao_reversa": d_rev,
            "regras_nesh_posicao": nesh,
            "pareceres_oma": oma,
            "lc214_anexo": lc.get("anexo", ""),
            "lc214_cst": lc.get("cst", ""),
            "lc214_cclasstrib": lc.get("cClassTrib", ""),
        })
        if len(resultados) >= limit:
            break

    return {"resultados": resultados}

@router.post("/recompilar")
def recompilar_base_local():
    global _base_cache
    try:
        res = compilar_fontes_para_json()
        _base_cache = {}
        load_base_fiscal()
        return {"status": "recompiled", **res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao compilar fontes fiscais: {str(e)}")
