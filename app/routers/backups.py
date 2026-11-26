import os
import json
from fastapi import APIRouter, HTTPException
from sqlalchemy import MetaData, Table, update, delete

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

            applied = dict(data.get("applied_values", {}))
            trib_bkp = data.get("tributos_backup")
            if trib_bkp and trib_bkp.get("applied_values"):
                t_name = trib_bkp.get("table", "tributos")
                for k, v in trib_bkp["applied_values"].items():
                    applied[f"{t_name}.{k}"] = v

            files.append({
                "filename": fname,
                "table": data.get("table", ""),
                "tributos_table": trib_bkp.get("table", "") if trib_bkp else "",
                "records_count": len(data.get("previous_values", [])),
                "applied_values": applied,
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

        meta = MetaData()
        table = Table(table_name, meta, autoload_with=engine)
        if pk_column not in table.c:
            raise HTTPException(
                status_code=400,
                detail=f"Coluna chave '{pk_column}' não existe na tabela '{table_name}' do banco atual.",
            )

        pk_col = table.c[pk_column]
        restored_count = 0

        with engine.begin() as conn:
            # 1. Restaura a tabela principal (ex: produto)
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

            # 2. Restaura a tabela secundária de tributos (ex: produto_tributos), se existir no backup
            trib_bkp = backup_data.get("tributos_backup")
            if trib_bkp and trib_bkp.get("table") and trib_bkp.get("fk_column"):
                trib_table = Table(trib_bkp["table"], meta, autoload_with=engine)
                fk_name = trib_bkp["fk_column"]
                if fk_name in trib_table.c:
                    fk_col = trib_table.c[fk_name]

                    # Remove registros que não existiam antes e foram inseridos pelo lote
                    inserted_ids = trib_bkp.get("inserted_ids", [])
                    if inserted_ids:
                        conn.execute(delete(trib_table).where(fk_col.in_(inserted_ids)))

                    # Restaura valores anteriores dos registros que já existiam
                    for trow in trib_bkp.get("previous_values", []):
                        fk_val = trow.get(fk_name)
                        if fk_val is None:
                            continue
                        tvals = {
                            k: v for k, v in trow.items()
                            if k != fk_name and k in trib_table.c
                        }
                        if tvals:
                            conn.execute(
                                update(trib_table).where(fk_col == fk_val).values(**tvals)
                            )

        return {
            "status": "restored",
            "restored_count": restored_count,
            "table": table_name,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao restaurar backup: {str(e)}")
