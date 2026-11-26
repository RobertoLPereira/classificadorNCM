import os
import webbrowser
import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import STATIC_DIR
from app.routers import backups, database, terms, profiles, siscomex, auditoria
app = FastAPI(title="Classificador NCM PDV")

# Registro dos grupos de rotas
app.include_router(database.router)
app.include_router(terms.router)
app.include_router(profiles.router)
app.include_router(siscomex.router)
app.include_router(backups.router)
app.include_router(auditoria.router)

# Servir Frontend Estático (PWA)
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

if __name__ == "__main__":
    port = 8100
    webbrowser.open(f"http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
