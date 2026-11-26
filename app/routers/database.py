import os
import json
from datetime import datetime
from typing import List, Optional, Any, Dict
from urllib.parse import quote_plus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, inspect, MetaData, Table,
    select, update, insert, and_, or_, not_, cast, String,
)

from app.config import BACKUP_DIR
from app.state import db_state

router = APIRouter(prefix="/api", tags=["Banco de Dados"])


class ConnectionConfig(BaseModel):
    db_type: str
    host: Optional[str] = "localhost"
    port: Optional[int] = None
    user: Optional[str] = ""
    password: Optional[str] = ""
    database: str
    charset: Optional[str] = "utf8mb4"


class FilterCondition(BaseModel):
    column: str
    operator: str
    value: Optional[str] = ""


class TributosJoinConfig(BaseModel):
    table_name: str
    fk_column: str
    columns: List[str] = []


class SearchRequest(BaseModel):
    table_name: str
    columns: List[str]
    pk_column: str
    logic: str = "AND"
    filters: List[FilterCondition] = []
    limit: int = 200
    tributos_config: Optional[TributosJoinConfig] = None


class TributosUpdateConfig(BaseModel):
    table_name: str
    fk_column: str
    fields: Dict[str, str] = {}


class BatchUpdateRequest(BaseModel):
    table_name: str
    pk_column: str
    target_column: str
    new_ncm: str
    format_with_dots: bool = False
    ids: List[Any]
    fiscal_fields: Optional[Dict[str, str]] = None
    extra_fields: Optional[Dict[str, Any]] = None
    tributos_update: Optional[TributosUpdateConfig] = None


@router.post("/connect")
def connect_db(cfg: ConnectionConfig):
    try:
        db_type = cfg.db_type.lower()
        if db_type == "sqlite":
            if not os.path.exists(cfg.database):
                raise HTTPException(status_code=400, detail="Arquivo SQLite não encontrado.")
            url = f"sqlite:///{cfg.database}"
        elif db_type == "mysql":
            port = cfg.port or 3306
            pwd = quote_plus(cfg.password or "")
            url = f"mysql+pymysql://{cfg.user}:{pwd}@{cfg.host}:{port}/{cfg.database}?charset={cfg.charset}"
        elif db_type == "postgresql":
            port = cfg.port or 5432
            pwd = quote_plus(cfg.password or "")
            url = f"postgresql+psycopg2://{cfg.user}:{pwd}@{cfg.host}:{port}/{cfg.database}"
        else:
            raise HTTPException(status_code=400, detail="Tipo de banco não suportado.")

        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect():
            pass

        db_state["engine"] = engine
        db_state["metadata"] = MetaData()
        db_state["db_type"] = db_type

        inspector = inspect(engine)
        return {"status": "connected", "tables": sorted(inspector.get_table_names())}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao conectar: {str(e)}")


@router.get("/tables/{table_name}/columns")
def get_table_columns(table_name: str):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(status_code=400, detail="Banco de dados não conectado.")

    try:
        inspector = inspect(engine)
        columns_info = inspector.get_columns(table_name)
        pk_cols = inspector.get_pk_constraint(table_name).get("constrained_columns", [])

        columns = [
            {
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "is_pk": col["name"] in pk_cols,
            }
            for col in columns_info
        ]
        suggested_pk = pk_cols[0] if pk_cols else (columns[0]["name"] if columns else "")
        return {"columns": columns, "suggested_pk": suggested_pk}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao ler colunas: {str(e)}")


@router.post("/query")
def query_products(req: SearchRequest):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(status_code=400, detail="Banco de dados não conectado.")

    try:
        meta = MetaData()
        table = Table(req.table_name, meta, autoload_with=engine)
        selected_cols = list(dict.fromkeys([req.pk_column] + req.columns))
        cols_to_fetch = [table.c[c] for c in selected_cols if c in table.c]

        trib_table = None
        if req.tributos_config and req.tributos_config.table_name and req.tributos_config.fk_column:
            trib_table = Table(req.tributos_config.table_name, meta, autoload_with=engine)
            for tc in req.tributos_config.columns:
                if tc in trib_table.c and tc not in selected_cols:
                    col_expr = trib_table.c[tc].label(f"trib__{tc}" if tc in table.c else tc)
                    cols_to_fetch.append(col_expr)

        stmt = select(*cols_to_fetch)
        if trib_table is not None and req.pk_column in table.c and req.tributos_config.fk_column in trib_table.c:
            stmt = stmt.select_from(
                table.outerjoin(
                    trib_table,
                    table.c[req.pk_column] == trib_table.c[req.tributos_config.fk_column],
                )
            )

        clauses = []
        for f in req.filters:
            target_col = None
            if f.column.startswith("trib.") and trib_table is not None:
                raw_col = f.column[5:]
                if raw_col in trib_table.c:
                    target_col = trib_table.c[raw_col]
            elif f.column in table.c:
                target_col = table.c[f.column]
            elif trib_table is not None and f.column in trib_table.c:
                target_col = trib_table.c[f.column]

            if target_col is None:
                continue

            col_obj = cast(target_col, String)
            val = (f.value or "").strip()

            if f.operator == "contains" and val:
                clauses.append(col_obj.ilike(f"%{val}%"))
            elif f.operator == "not_contains" and val:
                clauses.append(not_(col_obj.ilike(f"%{val}%")))
            elif f.operator == "equals" and val:
                clauses.append(col_obj == val)
            elif f.operator == "starts_with" and val:
                clauses.append(col_obj.ilike(f"{val}%"))
            elif f.operator == "is_empty":
                clauses.append(or_(target_col.is_(None), col_obj == ""))

        if clauses:
            stmt = stmt.where(and_(*clauses) if req.logic.upper() == "AND" else or_(*clauses))

        with engine.connect() as conn:
            rows = [dict(row._mapping) for row in conn.execute(stmt.limit(req.limit))]

        return {"total": len(rows), "rows": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na consulta: {str(e)}")
@router.post("/update-ncm")
def update_ncm_batch(req: BatchUpdateRequest):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(status_code=400, detail="Banco de dados não conectado.")
    if not req.ids:
        raise HTTPException(status_code=400, detail="Nenhum registro selecionado.")

    digits = "".join(filter(str.isdigit, req.new_ncm))
    if len(digits) != 8:
        raise HTTPException(status_code=400, detail="A NCM deve conter exatamente 8 dígitos numéricos.")

    formatted_ncm = f"{digits[:4]}.{digits[4:6]}.{digits[6:]}" if req.format_with_dots else digits

    try:
        meta = MetaData()
        table = Table(req.table_name, meta, autoload_with=engine)
        if req.pk_column not in table.c or req.target_column not in table.c:
            raise HTTPException(status_code=400, detail="Coluna chave ou coluna NCM inválida.")

        pk_col = table.c[req.pk_column]
        values_to_update: Dict[str, Any] = {req.target_column: formatted_ncm}
        cols_to_backup = [pk_col, table.c[req.target_column]]

        if req.fiscal_fields:
            for col_name, col_val in req.fiscal_fields.items():
                if col_name and col_name in table.c and str(col_val).strip() != "":
                    values_to_update[col_name] = str(col_val).strip()
                    cols_to_backup.append(table.c[col_name])

        if req.extra_fields:
            for k, v in req.extra_fields.items():
                if k in table.c:
                    values_to_update[k] = v
                    cols_to_backup.append(table.c[k])

        # Prepara atualização opcional na tabela secundária de tributos (ex: produto_tributos)
        trib_table = None
        trib_values: Dict[str, Any] = {}
        old_trib_records: List[Dict[str, Any]] = []
        existing_trib_ids = set()

        if req.tributos_update and req.tributos_update.table_name and req.tributos_update.fk_column:
            trib_table = Table(req.tributos_update.table_name, meta, autoload_with=engine)
            fk_name = req.tributos_update.fk_column
            if fk_name not in trib_table.c:
                raise HTTPException(
                    status_code=400,
                    detail=f"Chave estrangeira '{fk_name}' não encontrada na tabela '{req.tributos_update.table_name}'.",
                )

            trib_cols_backup = [trib_table.c[fk_name]]
            for col_name, col_val in (req.tributos_update.fields or {}).items():
                if col_name and col_name in trib_table.c and str(col_val).strip() != "":
                    trib_values[col_name] = str(col_val).strip()
                    trib_cols_backup.append(trib_table.c[col_name])

            if trib_values:
                with engine.connect() as conn:
                    rows_t = conn.execute(
                        select(*trib_cols_backup).where(trib_table.c[fk_name].in_(req.ids))
                    ).all()
                    old_trib_records = [dict(r._mapping) for r in rows_t]
                    existing_trib_ids = {r[fk_name] for r in old_trib_records}

        # Backup completo antes de alterar
        with engine.connect() as conn:
            old_records = [dict(r._mapping) for r in conn.execute(select(*cols_to_backup).where(pk_col.in_(req.ids)))]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(BACKUP_DIR, f"backup_{req.table_name}_{timestamp}.json")
        backup_payload: Dict[str, Any] = {
            "table": req.table_name,
            "pk_column": req.pk_column,
            "applied_values": values_to_update,
            "previous_values": old_records,
        }
        if trib_table is not None and trib_values:
            backup_payload["tributos_backup"] = {
                "table": req.tributos_update.table_name,
                "fk_column": req.tributos_update.fk_column,
                "applied_values": trib_values,
                "previous_values": old_trib_records,
                "inserted_ids": [pid for pid in req.ids if pid not in existing_trib_ids],
            }

        with open(backup_file, "w", encoding="utf-8") as bf:
            json.dump(backup_payload, bf, ensure_ascii=False, indent=2, default=str)

        # Gravação transacional (1 ou 2 tabelas)
        with engine.begin() as conn:
            res = conn.execute(update(table).where(pk_col.in_(req.ids)).values(**values_to_update))

            if trib_table is not None and trib_values:
                fk_col = trib_table.c[req.tributos_update.fk_column]
                if existing_trib_ids:
                    conn.execute(
                        update(trib_table)
                        .where(fk_col.in_(list(existing_trib_ids)))
                        .values(**trib_values)
                    )
                missing_ids = [pid for pid in req.ids if pid not in existing_trib_ids]
                if missing_ids:
                    conn.execute(
                        insert(trib_table),
                        [{req.tributos_update.fk_column: pid, **trib_values} for pid in missing_ids],
                    )

        updated_cols = list(values_to_update.keys()) + [
            f"{req.tributos_update.table_name}.{k}" for k in trib_values.keys()
        ]
        return {
            "status": "success",
            "updated_count": res.rowcount,
            "applied_ncm": formatted_ncm,
            "updated_columns": updated_cols,
            "backup_file": backup_file,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar registros: {str(e)}")
