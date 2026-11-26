import os
import sys

def get_base_path() -> str:
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BASE_PATH = get_base_path()
STATIC_DIR = os.path.join(BASE_PATH, "static")

WORK_DIR = os.getcwd()
BACKUP_DIR = os.path.join(WORK_DIR, "backups")
TERMS_FILE = os.path.join(WORK_DIR, "termos_ncm.json")
PROFILES_FILE = os.path.join(WORK_DIR, "perfis_clientes.json")
NCM_TABLE_FILE = os.path.join(WORK_DIR, "tabela_ncm_siscomex.json")
BUNDLED_NCM_FILE = os.path.join(STATIC_DIR, "tabela_ncm_siscomex.json")

os.makedirs(BACKUP_DIR, exist_ok=True)
