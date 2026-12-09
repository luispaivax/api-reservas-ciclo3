from sqlalchemy.orm import Session
from sqlalchemy import text

from app.models import Reserva, Sala
from app.schemas import ReservaCreate


class ReservaNaoEncontrada(Exception):
    pass


class ReservaDeOutroUsuario(Exception):
    pass


class ReservaJaCancelada(Exception):
    pass


class SalaNaoEncontrada(Exception):
    pass


class SalaInativa(Exception):
    pass


class ReservaConflitante(Exception):
    pass


def listar_reservas_do_usuario(db: Session, usuario_id: int):
    return db.query(Reserva).filter(
        Reserva.usuario_id == usuario_id
    ).order_by(Reserva.inicio, Reserva.id).all()



def cancelar_reserva(
    db: Session,
    reserva_id: int,
    usuario_id: int,
    admin: bool = False
):
    reserva = db.get(Reserva, reserva_id)

    if reserva is None:
        raise ReservaNaoEncontrada

    if reserva.usuario_id != usuario_id and not admin:
        raise ReservaDeOutroUsuario

    if reserva.status == "cancelada":
        raise ReservaJaCancelada

    reserva.status = "cancelada"

    db.commit()
    db.refresh(reserva)

    return reserva

def verificar_conflito(db: Session, dados: ReservaCreate) -> bool:

    conflito = db.query(Reserva).filter(
        Reserva.sala_id == dados.sala_id,
        Reserva.status == "ativa",
        Reserva.inicio < dados.fim,
        Reserva.fim > dados.inicio
    ).first()

    return conflito is not None

def criar_reserva(
    db: Session,
    dados: ReservaCreate,
    usuario_id: int
):
    try:
        db.rollback()

        db.execute(text("BEGIN IMMEDIATE"))

        sala = db.get(Sala, dados.sala_id)

        if sala is None:
            raise SalaNaoEncontrada

        if not sala.ativo:
            raise SalaInativa

        if verificar_conflito(db, dados):
            raise ReservaConflitante

        reserva = Reserva(
            usuario_id=usuario_id,
            sala_id=dados.sala_id,
            inicio=dados.inicio,
            fim=dados.fim,
            status="ativa"
        )

        db.add(reserva)
        db.commit()
        db.refresh(reserva)

        return reserva

    except Exception:
        db.rollback()
        raise
