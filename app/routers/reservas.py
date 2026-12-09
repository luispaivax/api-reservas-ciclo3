from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import obter_usuario_atual
from app.models import Usuario
from app.schemas import ReservaResponse, ReservaCreate
from app.services import reserva as reserva_service


router = APIRouter(
    prefix="/reservas",
    tags=["Reservas"]
)


@router.get("/minhas", response_model=list[ReservaResponse])
def listar_minhas_reservas(
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db)
):
    return reserva_service.listar_reservas_do_usuario(db, usuario.id)


@router.delete("/{reserva_id}", response_model=ReservaResponse)
def cancelar_reserva(
    reserva_id: int = Path(gt=0, le=2**63 - 1),
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db)
):
    try:
        return reserva_service.cancelar_reserva(
            db,
            reserva_id,
            usuario.id,
            admin=usuario.admin
        )

    except reserva_service.ReservaNaoEncontrada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reserva não encontrada."
        )

    except reserva_service.ReservaDeOutroUsuario:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para cancelar esta reserva."
        )

    except reserva_service.ReservaJaCancelada:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esta reserva já está cancelada."
        )

@router.post(
    "/",
    response_model=ReservaResponse,
    status_code=status.HTTP_201_CREATED
)
def criar_reserva(
    dados: ReservaCreate,
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db)
):
    try:
        return reserva_service.criar_reserva(
            db,
            dados,
            usuario.id
        )

    except reserva_service.SalaNaoEncontrada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sala não encontrada."
        )

    except reserva_service.SalaInativa:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A sala está inativa."
        )

    except reserva_service.ReservaConflitante:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma reserva para esta sala no horário informado."
        )
