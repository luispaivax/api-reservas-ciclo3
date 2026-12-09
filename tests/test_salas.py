import os

os.environ.setdefault("SECRET_KEY", "chave-somente-para-testes-com-32-bytes-ou-mais")

import asyncio
import json
import unittest
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Sala, Usuario
from app.security import JWT_ALGORITHM, SECRET_KEY, gerar_hash_senha, gerar_token

NOVA_SALA = {
    "nome": "Sala Nova",
    "tipo": "sala",
    "descricao": "Sala de testes",
    "capacidade": 20,
}


def requisitar(metodo, caminho, token=None, corpo=None):
    cabecalhos = []
    dados = b""
    if token is not None:
        cabecalhos.append((b"authorization", f"Bearer {token}".encode()))
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        cabecalhos.append((b"content-type", b"application/json"))
        cabecalhos.append((b"content-length", str(len(dados)).encode()))

    escopo = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": metodo,
        "scheme": "http",
        "path": caminho,
        "raw_path": caminho.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": cabecalhos,
        "client": ("teste", 1),
        "server": ("teste", 80),
    }
    mensagens = []

    async def receive():
        return {"type": "http.request", "body": dados, "more_body": False}

    async def send(mensagem):
        mensagens.append(mensagem)

    asyncio.run(app(escopo, receive, send))

    codigo = mensagens[0]["status"]
    resposta = b"".join(m.get("body", b"") for m in mensagens[1:])
    return codigo, json.loads(resposta) if resposta else None


class BaseSalas(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.sessao = sessionmaker(bind=self.engine)
        self.db = self.sessao()

        def banco_de_teste():
            db = self.sessao()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = banco_de_teste

        self.comum = self._usuario("comum@teste.com")
        self.admin = self._usuario("admin@teste.com", admin=True)
        self.inativo = self._usuario("inativo@teste.com", admin=True, ativo=False)
        self.sala = self._sala()

        self.token_comum = gerar_token(self.comum.id)
        self.token_admin = gerar_token(self.admin.id)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def _usuario(self, email, admin=False, ativo=True):
        usuario = Usuario(
            nome="Usuario Teste",
            email=email,
            senha_hash=gerar_hash_senha("SenhaForte123"),
            admin=admin,
            ativo=ativo,
        )
        self.db.add(usuario)
        self.db.commit()
        self.db.refresh(usuario)
        return usuario

    def _sala(self, nome="Sala Existente"):
        sala = Sala(nome=nome, tipo="sala", descricao=None, capacidade=10)
        self.db.add(sala)
        self.db.commit()
        self.db.refresh(sala)
        return sala

    def _estado_sala(self):
        self.db.expire_all()
        sala = self.db.get(Sala, self.sala.id)
        return sala.nome, sala.capacidade, sala.ativo

    def _token_expirado(self, usuario_id):
        agora = datetime.now(timezone.utc)
        return jwt.encode(
            {
                "sub": str(usuario_id),
                "iat": agora - timedelta(hours=2),
                "exp": agora - timedelta(hours=1),
            },
            SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )


class TestUsuarioComum(BaseSalas):
    def test_nao_cria_sala(self):
        codigo, _ = requisitar("POST", "/salas/", self.token_comum, NOVA_SALA)
        self.assertEqual(codigo, 403)
        self.assertEqual(self.db.query(Sala).count(), 1)

    def test_nao_atualiza_sala(self):
        codigo, _ = requisitar(
            "PATCH", f"/salas/{self.sala.id}", self.token_comum, {"nome": "Alterada"}
        )
        self.assertEqual(codigo, 403)
        self.assertEqual(self._estado_sala(), ("Sala Existente", 10, True))

    def test_nao_exclui_sala(self):
        codigo, _ = requisitar("DELETE", f"/salas/{self.sala.id}", self.token_comum)
        self.assertEqual(codigo, 403)
        self.assertEqual(self._estado_sala(), ("Sala Existente", 10, True))

    def test_consulta_continua_funcionando(self):
        codigo, lista = requisitar("GET", "/salas/", self.token_comum)
        self.assertEqual(codigo, 200)
        self.assertEqual([s["id"] for s in lista], [self.sala.id])

        codigo, sala = requisitar("GET", f"/salas/{self.sala.id}", self.token_comum)
        self.assertEqual(codigo, 200)
        self.assertEqual(sala["nome"], "Sala Existente")

    def test_admin_no_corpo_e_rejeitado_e_nao_promove(self):
        corpo = dict(NOVA_SALA, admin=True)
        codigo, _ = requisitar("POST", "/salas/", self.token_comum, corpo)
        self.assertEqual(codigo, 403)
        self.assertEqual(self.db.query(Sala).count(), 1)

        codigo, _ = requisitar(
            "PATCH", f"/salas/{self.sala.id}", self.token_comum, {"admin": True}
        )
        self.assertEqual(codigo, 403)

        self.db.expire_all()
        self.assertFalse(self.db.get(Usuario, self.comum.id).admin)

    def test_resposta_403_sem_detalhes_internos(self):
        _, corpo = requisitar("POST", "/salas/", self.token_comum, NOVA_SALA)
        self.assertEqual(corpo, {"detail": "Acesso restrito a administradores."})


class TestAdministrador(BaseSalas):
    def test_cria_sala(self):
        codigo, sala = requisitar("POST", "/salas/", self.token_admin, NOVA_SALA)
        self.assertEqual(codigo, 201)
        self.assertEqual(sala["nome"], "Sala Nova")
        self.assertEqual(self.db.query(Sala).count(), 2)

    def test_atualiza_sala(self):
        codigo, sala = requisitar(
            "PATCH",
            f"/salas/{self.sala.id}",
            self.token_admin,
            {"nome": "Alterada", "capacidade": 30},
        )
        self.assertEqual(codigo, 200)
        self.assertEqual(sala["nome"], "Alterada")
        self.assertEqual(self._estado_sala(), ("Alterada", 30, True))

    def test_exclui_sala_logicamente(self):
        codigo, _ = requisitar("DELETE", f"/salas/{self.sala.id}", self.token_admin)
        self.assertEqual(codigo, 204)
        self.assertEqual(self._estado_sala(), ("Sala Existente", 10, False))

    def test_sala_inexistente_continua_404(self):
        codigo, _ = requisitar("DELETE", "/salas/9999", self.token_admin)
        self.assertEqual(codigo, 404)

    def test_consulta_continua_funcionando(self):
        codigo, _ = requisitar("GET", "/salas/", self.token_admin)
        self.assertEqual(codigo, 200)


class TestSemAutenticacao(BaseSalas):
    def _assert_401_sem_efeito(self, token):
        casos = [
            ("POST", "/salas/", NOVA_SALA),
            ("PATCH", f"/salas/{self.sala.id}", {"nome": "Alterada"}),
            ("DELETE", f"/salas/{self.sala.id}", None),
        ]
        for metodo, caminho, corpo in casos:
            with self.subTest(metodo=metodo):
                codigo, _ = requisitar(metodo, caminho, token, corpo)
                self.assertEqual(codigo, 401)
        self.assertEqual(self.db.query(Sala).count(), 1)
        self.assertEqual(self._estado_sala(), ("Sala Existente", 10, True))

    def test_sem_token(self):
        self._assert_401_sem_efeito(None)

    def test_token_invalido(self):
        self._assert_401_sem_efeito("token-invalido")

    def test_token_expirado(self):
        self._assert_401_sem_efeito(self._token_expirado(self.admin.id))

    def test_token_assinado_com_outra_chave(self):
        agora = datetime.now(timezone.utc)
        falso = jwt.encode(
            {"sub": str(self.admin.id), "iat": agora, "exp": agora + timedelta(hours=1)},
            "outra-chave-de-teste-com-mais-de-32-bytes-aqui",
            algorithm=JWT_ALGORITHM,
        )
        self._assert_401_sem_efeito(falso)

    def test_usuario_inativo(self):
        self._assert_401_sem_efeito(gerar_token(self.inativo.id))

    def test_usuario_inexistente(self):
        self._assert_401_sem_efeito(gerar_token(9999))

    def test_autenticacao_vem_antes_da_validacao_do_corpo(self):
        codigo, _ = requisitar("POST", "/salas/", None, {"nome": ""})
        self.assertEqual(codigo, 401)

        codigo, _ = requisitar("POST", "/salas/", self.token_comum, {"nome": ""})
        self.assertEqual(codigo, 403)

    def test_consulta_publica_sem_token(self):
        codigo, _ = requisitar("GET", "/salas/")
        self.assertEqual(codigo, 200)

        codigo, _ = requisitar("GET", f"/salas/{self.sala.id}")
        self.assertEqual(codigo, 200)


if __name__ == "__main__":
    unittest.main()
