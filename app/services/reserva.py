from sqlalchemy.orm import Session

from app.models import Reserva


class ReservaNaoEncontrada(Exception):
    pass


class ReservaDeOutroUsuario(Exception):
    pass


class ReservaJaCancelada(Exception):
    pass


def listar_reservas_do_usuario(db: Session, usuario_id: int):
    return db.query(Reserva).filter(
        Reserva.usuario_id == usuario_id
    ).order_by(Reserva.inicio, Reserva.id).all()


def cancelar_reserva(db: Session, reserva_id: int, usuario_id: int):
    reserva = db.get(Reserva, reserva_id)

    if reserva is None:
        raise ReservaNaoEncontrada

    if reserva.usuario_id != usuario_id:
        raise ReservaDeOutroUsuario

    if reserva.status == "cancelada":
        raise ReservaJaCancelada

    reserva.status = "cancelada"

    db.commit()
    db.refresh(reserva)

    return reserva
