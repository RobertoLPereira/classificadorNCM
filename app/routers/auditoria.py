import os
import re
import json
from datetime import datetime
from typing import List, Optional, Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import MetaData, Table, select, update, insert

from app.config import BACKUP_DIR
from app.state import db_state
from app.routers.siscomex import load_base_fiscal, _norm

router = APIRouter(prefix="/api/auditoria", tags=["Auditoria Fiscal Universal"])

NCMS_GENERICOS = {"00000000", "99999999", "11111111", "12345678","19059090"}


class SchemaMapping(BaseModel):
    table_name: str
    pk_column: str
    col_descricao: str
    col_ncm: str
    col_gtin: Optional[str] = ""
    col_icms: Optional[str] = ""
    col_cfop: Optional[str] = ""
    col_ibs_cst: Optional[str] = ""
    col_cclasstrib: Optional[str] = ""
    tributos_table: Optional[str] = ""
    tributos_fk: Optional[str] = ""


class AuditRequest(BaseModel):
    crt_loja: str = "1"  # "1" = Simples Nacional, "3" = Regime Normal
    limit: int = 500
    schema_map: SchemaMapping


class AuditFixRequest(BaseModel):
    crt_loja: str = "1"
    format_with_dots: bool = False
    ids: List[Any]
    schema_map: SchemaMapping


def _validar_gtin(codigo: str) -> str:
    digs = re.sub(r"\D", "", str(codigo or ""))
    if not digs or set(digs) == {"0"} or len(digs) not in (8, 12, 13, 14):
        return "SEM GTIN"
    soma = sum(int(d) * (3 if (len(digs) - 1 - i) % 2 == 0 else 1) for i, d in enumerate(digs[:-1]))
    dv = (10 - (soma % 10)) % 10
    return digs if int(digs[-1]) == dv else "SEM GTIN"


def _sugerir_ncm_alta_confianca(descricao: str, base_ncms: dict) -> Optional[tuple[str, dict]]:
    desc_n = _norm(descricao)
    palavras = [p for p in re.findall(r"[a-z0-9]+", desc_n) if len(p) >= 3]
    if not palavras:
        return None

    melhor_score, melhor_par = 0, None
    for ncm, item in base_ncms.items():
        d_norm = item.get("d_norm", "")
        hits = sum(1 for p in palavras if p in d_norm)
        if hits == 0:
            continue
        score = (hits * 35) + (100 if desc_n in d_norm else 0)
        if len(palavras) > 1 and hits == len(palavras):
            score += 120
        if score > melhor_score:
            melhor_score = score
            melhor_par = (ncm, item)

    # Só sugere automaticamente se tiver alta confiança (evita falsos positivos no lote)
    return melhor_par if melhor_score >= 70 else None


def _diagnosticar_linha(row: dict, m: SchemaMapping, crt: str, base_ncms: dict) -> dict:
    problemas = []
    sug_prod = {}
    sug_trib = {}

    trib_cols = set(row.get("_trib_cols", []))
    def set_sug(col: str, val: Any):
        if not col:
            return
        if col in trib_cols:
            sug_trib[col] = val
        else:
            sug_prod[col] = val

    desc = str(row.get(m.col_descricao) or "").strip()
    ncm_raw = str(row.get(m.col_ncm) or "").strip()
    ncm_digs = re.sub(r"\D", "", ncm_raw)
    ncm_invalido = len(ncm_digs) != 8 or ncm_digs in NCMS_GENERICOS or ncm_digs not in base_ncms
    ncm_bloqueante = False

    info_ncm = base_ncms.get(ncm_digs) if not ncm_invalido else None
    if ncm_invalido:
        sug_auto = _sugerir_ncm_alta_confianca(desc, base_ncms)
        if sug_auto:
            ncm_digs, info_ncm = sug_auto
            problemas.append(f"NCM '{ncm_raw or 'VAZIO'}' inválido → Sugerido: {ncm_digs} ({info_ncm.get('d_curta', '')})")
            set_sug(m.col_ncm, ncm_digs)
            ncm_invalido = False
        else:
            problemas.append(f"NCM '{ncm_raw or 'VAZIO'}' ausente/inválido (revisão manual necessária)")
            ncm_bloqueante = True

    # GTIN / cEAN
    if m.col_gtin:
        gtin_atual = str(row.get(m.col_gtin) or "").strip()
        gtin_ok = _validar_gtin(gtin_atual)
        if gtin_atual != gtin_ok:
            problemas.append(f"GTIN inválido ('{gtin_atual}' → '{gtin_ok}')")
            set_sug(m.col_gtin, gtin_ok)

    # ICMS e CFOP conforme CRT
    cst_atual = str(row.get(m.col_icms) or "").strip() if m.col_icms else ""
    cfop_atual = str(row.get(m.col_cfop) or "").strip() if m.col_cfop else ""
    is_st = cst_atual in ("60", "500") or cfop_atual == "5405"

    if m.col_icms:
        cst_sug = ("500" if is_st else (cst_atual if cst_atual in ("102", "103", "300", "400") else "102")) if crt == "1" else ("60" if is_st else (cst_atual if cst_atual in ("00", "20", "40", "41") else "00"))
        if cst_atual != cst_sug:
            problemas.append(f"CST/CSOSN incompatível com CRT {crt} ('{cst_atual}' → '{cst_sug}')")
            set_sug(m.col_icms, cst_sug)

    if m.col_cfop:
        cfop_sug = "5405" if is_st else "5102"
        if cfop_atual != cfop_sug:
            problemas.append(f"CFOP padrão divergente ('{cfop_atual}' → '{cfop_sug}')")
            set_sug(m.col_cfop, cfop_sug)

    # Reforma Tributária LC 214/2025 (CST IBS/CBS + cClassTrib)
    if not ncm_invalido and info_ncm and (m.col_ibs_cst or m.col_cclasstrib):
        lc = info_ncm.get("lc214", {})
        cst_ibs_sug = str(lc.get("cst") or "000").zfill(3)
        cclass_sug = str(lc.get("cClassTrib") or "000001").zfill(6)
        anexo = lc.get("anexo") or "LC 214/2025"

        ibs_atual = str(row.get(m.col_ibs_cst) or "").strip().zfill(3) if (m.col_ibs_cst and row.get(m.col_ibs_cst)) else ""
        cls_atual = str(row.get(m.col_cclasstrib) or "").strip().zfill(6) if (m.col_cclasstrib and row.get(m.col_cclasstrib)) else ""

        if (m.col_ibs_cst and ibs_atual != cst_ibs_sug) or (m.col_cclasstrib and cls_atual != cclass_sug):
            problemas.append(f"LC 214 ({anexo}): ajustar para CST {cst_ibs_sug} / cClassTrib {cclass_sug}")
            if m.col_ibs_cst:
                set_sug(m.col_ibs_cst, cst_ibs_sug)
            if m.col_cclasstrib:
                set_sug(m.col_cclasstrib, cclass_sug)

    return {
        "id": row[m.pk_column],
        "descricao": desc,
        "ncm": ncm_raw,
        "ncm_bloqueante": ncm_bloqueante,
        "problemas": problemas,
        "sug_prod": sug_prod,
        "sug_trib": sug_trib,
    }
def _carregar_registros_mapeados(engine, m: SchemaMapping, ids: Optional[List[Any]] = None, limit: int = 500) -> list[dict]:
    meta = MetaData()
    t_prod = Table(m.table_name, meta, autoload_with=engine)
    t_trib = Table(m.tributos_table, meta, autoload_with=engine) if (m.tributos_table and m.tributos_fk) else None

    campos_desejados = [
        m.pk_column, m.col_descricao, m.col_ncm,
        m.col_gtin, m.col_icms, m.col_cfop, m.col_ibs_cst, m.col_cclasstrib,
    ]
    cols_select = []
    trib_cols_encontradas = []

    for c in dict.fromkeys([x for x in campos_desejados if x]):
        if c in t_prod.c:
            cols_select.append(t_prod.c[c])
        elif t_trib is not None and c in t_trib.c:
            cols_select.append(t_trib.c[c])
            trib_cols_encontradas.append(c)

    stmt = select(*cols_select)
    if t_trib is not None and m.pk_column in t_prod.c and m.tributos_fk in t_trib.c:
        stmt = stmt.select_from(t_prod.outerjoin(t_trib, t_prod.c[m.pk_column] == t_trib.c[m.tributos_fk]))

    if ids:
        stmt = stmt.where(t_prod.c[m.pk_column].in_(ids))
    else:
        stmt = stmt.limit(limit)

    with engine.connect() as conn:
        rows = []
        for r in conn.execute(stmt):
            d = dict(r._mapping)
            d["_trib_cols"] = trib_cols_encontradas
            rows.append(d)
        return rows


@router.post("/executar")
def executar_auditoria(req: AuditRequest):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(status_code=400, detail="Conecte-se primeiro ao banco de dados.")

    base = load_base_fiscal()
    base_ncms = base.get("ncms", {})
    if not base_ncms:
        raise HTTPException(status_code=400, detail="Base fiscal não carregada. Recompile ou importe o JSON na Aba 2.")

    try:
        rows = _carregar_registros_mapeados(engine, req.schema_map, limit=req.limit)
        pendencias = []
        qtd_ncm_inv = 0
        qtd_auto = 0

        for r in rows:
            diag = _diagnosticar_linha(r, req.schema_map, req.crt_loja, base_ncms)
            if diag["problemas"]:
                pendencias.append(diag)
                if diag["ncm_bloqueante"]:
                    qtd_ncm_inv += 1
                if diag["sug_prod"] or diag["sug_trib"]:
                    qtd_auto += 1

        return {
            "total_analisado": len(rows),
            "total_pendencias": len(pendencias),
            "qtd_ncm_invalido": qtd_ncm_inv,
            "qtd_corrigiveis_auto": qtd_auto,
            "itens": pendencias,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao auditar cadastro: {str(e)}")


@router.post("/aplicar")
def aplicar_saneamento(req: AuditFixRequest):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(status_code=400, detail="Conecte-se primeiro ao banco de dados.")
    if not req.ids:
        raise HTTPException(status_code=400, detail="Nenhum produto selecionado para saneamento.")

    base_ncms = load_base_fiscal().get("ncms", {})
    m = req.schema_map

    try:
        rows = _carregar_registros_mapeados(engine, m, ids=req.ids)
        meta = MetaData()
        t_prod = Table(m.table_name, meta, autoload_with=engine)
        t_trib = Table(m.tributos_table, meta, autoload_with=engine) if (m.tributos_table and m.tributos_fk) else None

        # Prepara backup completo dos registros que serão alterados
        backup_prod, backup_trib = [], []
        existente_trib = set()
        if t_trib is not None:
            with engine.connect() as conn:
                existente_trib = {
                    r[0] for r in conn.execute(select(t_trib.c[m.tributos_fk]).where(t_trib.c[m.tributos_fk].in_(req.ids)))
                }

        atualizados = 0
        with engine.begin() as conn:
            for r in rows:
                diag = _diagnosticar_linha(r, m, req.crt_loja, base_ncms)
                sp, st = diag["sug_prod"], diag["sug_trib"]
                if not sp and not st:
                    continue

                if m.col_ncm in sp and req.format_with_dots:
                    d = sp[m.col_ncm]
                    sp[m.col_ncm] = f"{d[:4]}.{d[4:6]}.{d[6:]}"

                pid = r[m.pk_column]
                if sp:
                    backup_prod.append({m.pk_column: pid, **{k: r.get(k) for k in sp}})
                    conn.execute(update(t_prod).where(t_prod.c[m.pk_column] == pid).values(**sp))

                if st and t_trib is not None:
                    if pid in existente_trib:
                        backup_trib.append({m.tributos_fk: pid, **{k: r.get(k) for k in st}})
                        conn.execute(update(t_trib).where(t_trib.c[m.tributos_fk] == pid).values(**st))
                    else:
                        conn.execute(insert(t_trib).values(**{m.tributos_fk: pid, **st}))

                atualizados += 1

        if atualizados > 0:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            bkp_path = os.path.join(BACKUP_DIR, f"backup_auditoria_{m.table_name}_{ts}.json")
            with open(bkp_path, "w", encoding="utf-8") as bf:
                json.dump(
                    {
                        "table": m.table_name,
                        "pk_column": m.pk_column,
                        "applied_values": {"saneamento_lote": f"{atualizados} itens"},
                        "previous_values": backup_prod,
                        "tributos_backup": {
                            "table": m.tributos_table,
                            "fk_column": m.tributos_fk,
                            "previous_values": backup_trib,
                            "inserted_ids": [pid for pid in req.ids if pid not in existente_trib],
                        } if (t_trib is not None and backup_trib) else None,
                    },
                    bf, ensure_ascii=False, indent=2, default=str,
                )

        return {"status": "ok", "total_atualizado": atualizados}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao aplicar saneamento: {str(e)}")
