import os
import json
from datetime import datetime
from typing import List, Optional, Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import TERMS_FILE

router = APIRouter(prefix="/api/terms", tags=["Memória Fiscal"])

DEFAULT_FISCAL_RULES = [
    {
        "id": "seed_arroz_branco",
        "ncm": "1006.30.21",
        "descricao_ncm": "Arroz Branco Polido (Tipo 1 / Tipo 2)",
        "termos_incluir": ["arroz"],
        "termos_excluir": ["parboilizado", "integral", "arboreo", "7 graos", "multigraos", "risoto", "temperado"],
        "cest": "",
        "csosn_cst": "102",
        "cst_pis_cofins": "49",
        "cst_ibs_cbs": "200",
        "cclasstrib": "200003",
        "alerta_fiscal": "Cesta Básica Nacional (Alíquota Zero IBS/CBS - Anexo I LC 214/2025). Conferir Origem (0 Nacional ou 1/2 se importado).",
        "usos": 10,
    },
    {
        "id": "seed_feijao_preto",
        "ncm": "0713.33.19",
        "descricao_ncm": "Feijão Preto Comum em Grão",
        "termos_incluir": ["feijao", "preto"],
        "termos_excluir": ["enlatado", "pronto", "feijoada"],
        "cest": "",
        "csosn_cst": "102",
        "cst_pis_cofins": "49",
        "cst_ibs_cbs": "200",
        "cclasstrib": "200003",
        "alerta_fiscal": "Cesta Básica Nacional (Alíquota Zero). Não possui CEST.",
        "usos": 9,
    },
    {
        "id": "seed_feijao_carioca",
        "ncm": "0713.33.99",
        "descricao_ncm": "Feijão Carioca Comum em Grão",
        "termos_incluir": ["feijao", "carioca"],
        "termos_excluir": ["enlatado", "pronto"],
        "cest": "",
        "csosn_cst": "102",
        "cst_pis_cofins": "49",
        "cst_ibs_cbs": "200",
        "cclasstrib": "200003",
        "alerta_fiscal": "Cesta Básica Nacional (Alíquota Zero). Não possui CEST.",
        "usos": 8,
    },
    {
        "id": "seed_oleo_soja",
        "ncm": "1507.90.11",
        "descricao_ncm": "Óleo de Soja Refinado (até 5L)",
        "termos_incluir": ["oleo", "soja"],
        "termos_excluir": ["oliva", "girassol", "milho", "canola"],
        "cest": "17.066.00",
        "csosn_cst": "500",
        "cst_pis_cofins": "49",
        "cst_ibs_cbs": "200",
        "cclasstrib": "200034",
        "alerta_fiscal": "Redução de 60% na Reforma Tributária (Anexo VII - cClassTrib 200034). Conferir ST na DANFE (CSOSN 500 vs 102).",
        "usos": 8,
    },
]

class TermRule(BaseModel):
    id: Optional[str] = None
    ncm: str
    descricao_ncm: str
    termos_incluir: List[str]
    termos_excluir: List[str] = []
    cest: Optional[str] = ""
    csosn_cst: Optional[str] = ""
    cst_pis_cofins: Optional[str] = ""
    cst_ibs_cbs: Optional[str] = ""
    cclasstrib: Optional[str] = ""
    alerta_fiscal: Optional[str] = ""

def save_terms(data: List[Dict[str, Any]]):
    with open(TERMS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_terms() -> List[Dict[str, Any]]:
    if not os.path.exists(TERMS_FILE):
        save_terms(DEFAULT_FISCAL_RULES)
        return DEFAULT_FISCAL_RULES
    try:
        with open(TERMS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return DEFAULT_FISCAL_RULES

@router.get("")
def get_terms():
    return sorted(load_terms(), key=lambda x: x.get("usos", 0), reverse=True)

@router.post("")
def upsert_term(rule: TermRule):
    digits = "".join(filter(str.isdigit, rule.ncm))
    if len(digits) != 8:
        raise HTTPException(status_code=400, detail="NCM inválido (precisa ter 8 dígitos).")

    formatted_ncm = f"{digits[:4]}.{digits[4:6]}.{digits[6:]}"
    terms = load_terms()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    inc = [t.strip().lower() for t in rule.termos_incluir if t.strip()]
    exc = [t.strip().lower() for t in rule.termos_excluir if t.strip()]
    if not inc:
        raise HTTPException(status_code=400, detail="Informe pelo menos um termo de inclusão.")

    fiscal_data = {
        "cest": (rule.cest or "").strip(),
        "csosn_cst": (rule.csosn_cst or "").strip(),
        "cst_pis_cofins": (rule.cst_pis_cofins or "").strip(),
        "cst_ibs_cbs": (rule.cst_ibs_cbs or "").strip(),
        "cclasstrib": (rule.cclasstrib or "").strip(),
        "alerta_fiscal": (rule.alerta_fiscal or "").strip(),
    }

    existing = next(
        (t for t in terms if t["ncm"] == formatted_ncm and set(t["termos_incluir"]) == set(inc)),
        None,
    )

    if existing:
        existing["descricao_ncm"] = rule.descricao_ncm.strip() or existing["descricao_ncm"]
        existing["termos_excluir"] = exc
        existing["usos"] = existing.get("usos", 1) + 1
        existing["atualizado_em"] = now_str
        existing.update(fiscal_data)
    else:
        terms.append({
            "id": str(int(datetime.now().timestamp() * 1000)),
            "ncm": formatted_ncm,
            "descricao_ncm": rule.descricao_ncm.strip() or f"NCM {formatted_ncm}",
            "termos_incluir": inc,
            "termos_excluir": exc,
            "usos": 1,
            "atualizado_em": now_str,
            **fiscal_data,
        })

    save_terms(terms)
    return {"status": "saved", "total": len(terms)}

@router.delete("/{term_id}")
def delete_term(term_id: str):
    terms = [t for t in load_terms() if t.get("id") != term_id]
    save_terms(terms)
    return {"status": "deleted"}
