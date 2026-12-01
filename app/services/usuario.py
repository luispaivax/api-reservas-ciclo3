from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models import Usuario
from app.schemas import UsuarioCreate
from app.security import gerar_hash_senha


def criar_usuario(db: Session, dados: UsuarioCreate):
    # Verifica se já existe um usuário com esse e-mail
    usuario_existente = db.query(Usuario).filter(
        Usuario.email == dados.email
    ).first()

    if usuario_existente:
        return None

    # Cria o usuário com a senha protegida por hash
    usuario = Usuario(
        nome=dados.nome,
        email=dados.email,
        senha_hash=gerar_hash_senha(dados.senha)
    )

    try:
        db.add(usuario)
        db.commit()
        db.refresh(usuario)

        return usuario

    except IntegrityError:
        db.rollback()
        raise
