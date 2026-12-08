"""Testes do login (POST /auth/login).

Executar na raiz do projeto:
    python -m unittest discover -s tests -v

Usa um banco SQLite em memoria, sem tocar no reservas.db. Chama o router
diretamente (sem TestClient), para nao exigir a dependencia httpx.
"""

import os

# security.py exige SECRET_KEY ao ser importado; usamos um valor so de teste.
os.environ.setdefault("SECRET_KEY", "chave-somente-para-testes-com-32-bytes-ou-mais")

import unittest

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.main import app
from app.models import Usuario
from app.routers.auth import login
from app.schemas import UsuarioLogin
from app.security import SECRET_KEY, gerar_hash_senha, validar_token

SENHA = "SenhaForte123"


class TestLogin(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()

        self.comum = self._criar("comum@teste.com", admin=False)
        self.admin = self._criar("admin@teste.com", admin=True)
        self.inativo = self._criar("inativo@teste.com", ativo=False)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _criar(self, email, admin=False, ativo=True):
        usuario = Usuario(
            nome="Usuario Teste",
            email=email,
            senha_hash=gerar_hash_senha(SENHA),
            admin=admin,
            ativo=ativo,
        )
        self.db.add(usuario)
        self.db.commit()
        self.db.refresh(usuario)
        return usuario

    def _login(self, email, senha):
        return login(UsuarioLogin(email=email, senha=senha), self.db)

    def _assert_recusado(self, email, senha):
        with self.assertRaises(HTTPException) as ctx:
            self._login(email, senha)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "E-mail ou senha inválidos.")

    def test_login_usuario_comum(self):
        resposta = self._login("comum@teste.com", SENHA)
        self.assertEqual(resposta.token_type, "bearer")
        self.assertEqual(validar_token(resposta.access_token), self.comum.id)

    def test_login_administrador(self):
        resposta = self._login("admin@teste.com", SENHA)
        self.assertEqual(validar_token(resposta.access_token), self.admin.id)

    def test_email_normalizado(self):
        resposta = self._login("  COMUM@Teste.com ", SENHA)
        self.assertEqual(validar_token(resposta.access_token), self.comum.id)

    def test_senha_incorreta(self):
        self._assert_recusado("comum@teste.com", "SenhaErrada999")

    def test_usuario_inexistente(self):
        self._assert_recusado("naoexiste@teste.com", SENHA)

    def test_usuario_desativado(self):
        self._assert_recusado("inativo@teste.com", SENHA)

    def test_mesma_mensagem_para_todas_as_falhas(self):
        mensagens = set()
        for email, senha in [
            ("comum@teste.com", "SenhaErrada999"),
            ("naoexiste@teste.com", SENHA),
            ("inativo@teste.com", SENHA),
        ]:
            with self.assertRaises(HTTPException) as ctx:
                self._login(email, senha)
            mensagens.add((ctx.exception.status_code, ctx.exception.detail))
        self.assertEqual(len(mensagens), 1)

    def test_dados_obrigatorios_ausentes(self):
        with self.assertRaises(ValidationError):
            UsuarioLogin(email="comum@teste.com")
        with self.assertRaises(ValidationError):
            UsuarioLogin(senha=SENHA)
        with self.assertRaises(ValidationError):
            UsuarioLogin(email="comum@teste.com", senha="")

    def test_resposta_sem_dados_sensiveis(self):
        resposta = self._login("comum@teste.com", SENHA)
        corpo = resposta.model_dump()
        self.assertEqual(set(corpo), {"access_token", "token_type"})

        texto = str(corpo)
        self.assertNotIn(SENHA, texto)
        self.assertNotIn(self.comum.senha_hash, texto)
        self.assertNotIn(SECRET_KEY, texto)

    def test_rota_registrada(self):
        caminhos = app.openapi()["paths"]
        self.assertIn("post", caminhos["/auth/login"])


if __name__ == "__main__":
    unittest.main()
