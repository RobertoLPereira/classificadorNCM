import os
import json
from fastapi import APIRouter, HTTPException
from sqlalchemy import MetaData, Table, update

from app.config import BACKUP_DIR
from app.state import db_state

router = APIRouter(prefix="/api/backups", tags=["Backups e Rollback"])

@router.get("")
def list_backups():
    if not os.path.exists(BACKUP_DIR):
        return []

    files = []
    for fname in sorted(os.listdir(BACKUP_DIR), reverse=True):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(BACKUP_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            files.append({
                "filename": fname,
                "table": data.get("table", ""),
                "records_count": len(data.get("previous_values", [])),
                "applied_values": data.get("applied_values", {}),
            })
        except Exception:
            continue
    return files

@router.post("/{filename}/restore")
def restore_backup(filename: str):
    engine = db_state.get("engine")
    if not engine:
        raise HTTPException(
            status_code=400,
            detail="Conecte-se primeiro ao banco de dados do cliente antes de restaurar.",
        )

    # Evita path traversal
    safe_name = os.path.basename(filename)
    fpath = os.path.join(BACKUP_DIR, safe_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Arquivo de backup não encontrado.")

    try:
        with open(fpath, "r", encoding="utf-8") as f:
            backup_data = json.load(f)

        table_name = backup_data["table"]
        pk_column = backup_data["pk_column"]
        previous_values = backup_data.get("previous_values", [])

        if not previous_values:
            raise HTTPException(status_code=400, detail="O arquivo de backup está vazio.")

        table = Table(table_name, MetaData(), autoload_with=engine)
        if pk_column not in table.c:
            raise HTTPException(
                status_code=400,
                detail=f"Coluna chave '{pk_column}' não existe na tabela '{table_name}' do banco atual.",
            )

        pk_col = table.c[pk_column]
        restored_count = 0

        with engine.begin() as conn:
            for row in previous_values:
                pk_val = row.get(pk_column)
                if pk_val is None:
                    continue
                vals_to_restore = {
                    k: v for k, v in row.items()
                    if k != pk_column and k in table.c
                }
                if vals_to_restore:
                    res = conn.execute(
                        update(table).where(pk_col == pk_val).values(**vals_to_restore)
                    )
                    restored_count += res.rowcount

        return {
            "status": "restored",
            "restored_count": restored_count,
            "table": table_name,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao restaurar backup: {str(e)}")
