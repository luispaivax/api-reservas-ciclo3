from sqlalchemy.orm import Session

from app.models import Usuario
from app.schemas import UsuarioLogin
from app.security import gerar_hash_senha, verificar_senha

# Hash usado quando o e-mail nao existe, para que a resposta demore
# o mesmo tempo e nao revele se o e-mail esta cadastrado.
_HASH_FICTICIO = gerar_hash_senha("senha-ficticia-para-igualar-tempo")


def autenticar_usuario(db: Session, dados: UsuarioLogin) -> Usuario | None:
    """Valida as credenciais e devolve o usuario, ou None se forem invalidas.

    Retorna None tanto para e-mail inexistente, senha incorreta ou usuario
    desativado, para que o chamador responda sempre da mesma forma.
    """
    usuario = db.query(Usuario).filter(
        Usuario.email == dados.email
    ).first()

    if usuario is None:
        verificar_senha(dados.senha, _HASH_FICTICIO)
        return None

    if not verificar_senha(dados.senha, usuario.senha_hash):
        return None

    if not usuario.ativo:
        return None

    return usuario
