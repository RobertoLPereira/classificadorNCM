import os
import json
from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import PROFILES_FILE

router = APIRouter(prefix="/api/profiles", tags=["Perfis de Clientes"])

class ProfilePayload(BaseModel):
    name: str
    config: Dict[str, Any]

def load_profiles() -> Dict[str, Any]:
    if not os.path.exists(PROFILES_FILE):
        return {}
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_profiles(data: Dict[str, Any]):
    with open(PROFILES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@router.get("")
def get_profiles_api():
    return load_profiles()

@router.post("")
def save_profile_api(payload: ProfilePayload):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome do perfil é obrigatório.")
    profiles = load_profiles()
    profiles[name] = payload.config
    save_profiles(profiles)
    return {"status": "saved"}

@router.delete("/{profile_name}")
def delete_profile_api(profile_name: str):
    profiles = load_profiles()
    if profile_name in profiles:
        del profiles[profile_name]
        save_profiles(profiles)
    return {"status": "deleted"}
