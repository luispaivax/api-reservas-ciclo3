from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import TokenResponse, UsuarioLogin
from app.security import gerar_token
from app.services import auth as auth_service


router = APIRouter(
    prefix="/auth",
    tags=["Autenticação"]
)


@router.post("/login", response_model=TokenResponse)
def login(
    dados: UsuarioLogin,
    db: Session = Depends(get_db)
):
    usuario = auth_service.autenticar_usuario(db, dados)

    if usuario is None:
        # Mensagem unica: nao revela se o e-mail existe nem o motivo da falha
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return TokenResponse(access_token=gerar_token(usuario.id))
