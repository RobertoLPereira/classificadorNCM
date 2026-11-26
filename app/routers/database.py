import os
import json
from datetime import datetime
from typing import List, Optional, Any, Dict
from urllib.parse import quote_plus

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, inspect, MetaData, Table,
    select, update, and_, or_, not_, cast, String,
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

class SearchRequest(BaseModel):
    table_name: str
    columns: List[str]
    pk_column: str
    logic: str = "AND"
    filters: List[FilterCondition] = []
    limit: int = 200

class BatchUpdateRequest(BaseModel):
    table_name: str
    pk_column: str
    target_column: str
    new_ncm: str
    format_with_dots: bool = False
    ids: List[Any]
    fiscal_fields: Optional[Dict[str, str]] = None
    extra_fields: Optional[Dict[str, Any]] = None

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
        table = Table(req.table_name, MetaData(), autoload_with=engine)
        selected_cols = list(dict.fromkeys([req.pk_column] + req.columns))
        cols_to_fetch = [table.c[c] for c in selected_cols if c in table.c]

        stmt = select(*cols_to_fetch)
        clauses = []
        for f in req.filters:
            if f.column not in table.c:
                continue
            col_obj = cast(table.c[f.column], String)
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
                clauses.append(or_(table.c[f.column].is_(None), col_obj == ""))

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
        table = Table(req.table_name, MetaData(), autoload_with=engine)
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

        with engine.connect() as conn:
            old_records = [dict(r._mapping) for r in conn.execute(select(*cols_to_backup).where(pk_col.in_(req.ids)))]

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(BACKUP_DIR, f"backup_{req.table_name}_{timestamp}.json")
        with open(backup_file, "w", encoding="utf-8") as bf:
            json.dump(
                {
                    "table": req.table_name,
                    "pk_column": req.pk_column,
                    "applied_values": values_to_update,
                    "previous_values": old_records,
                },
                bf, ensure_ascii=False, indent=2, default=str,
            )

        with engine.begin() as conn:
            res = conn.execute(update(table).where(pk_col.in_(req.ids)).values(**values_to_update))

        return {
            "status": "success",
            "updated_count": res.rowcount,
            "applied_ncm": formatted_ncm,
            "updated_columns": list(values_to_update.keys()),
            "backup_file": backup_file,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar registros: {str(e)}")
