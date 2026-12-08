from fastapi import FastAPI

from app.routers import auth, reservas, salas, usuarios

app = FastAPI(
    title="API de Reservas de Salas e Laboratórios",
    description="API REST para gerenciamento de salas e reservas.",
    version="1.0.0"
)

app.include_router(salas.router)
app.include_router(usuarios.router)
app.include_router(auth.router)
app.include_router(reservas.router)


@app.get("/", tags=["Status"])
def home():
    return {"mensagem": "API de Reservas em funcionamento"}
