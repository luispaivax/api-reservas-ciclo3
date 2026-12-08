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
from app.models import Reserva, Sala, Usuario
from app.security import JWT_ALGORITHM, SECRET_KEY, gerar_token


def requisitar(metodo, caminho, token=None):
    cabecalhos = []
    if token is not None:
        cabecalhos.append((b"authorization", f"Bearer {token}".encode()))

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
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(mensagem):
        mensagens.append(mensagem)

    asyncio.run(app(escopo, receive, send))

    codigo = mensagens[0]["status"]
    corpo = b"".join(m.get("body", b"") for m in mensagens[1:])
    return codigo, json.loads(corpo)


class BaseReservas(unittest.TestCase):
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

        self.dono = self._usuario("dono@teste.com")
        self.outro = self._usuario("outro@teste.com")
        self.sem_reservas = self._usuario("vazio@teste.com")
        self.inativo = self._usuario("inativo@teste.com", ativo=False)

        self.sala = Sala(nome="Sala 1", tipo="sala", capacidade=10)
        self.db.add(self.sala)
        self.db.commit()

        self.reserva_depois = self._reserva(self.dono, dias=2)
        self.reserva_antes = self._reserva(self.dono, dias=1)
        self.reserva_cancelada = self._reserva(self.dono, dias=3, status="cancelada")
        self.reserva_alheia = self._reserva(self.outro, dias=4)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)
        self.db.close()
        self.engine.dispose()

    def _usuario(self, email, ativo=True):
        usuario = Usuario(
            nome="Usuario Teste", email=email, senha_hash="x", ativo=ativo
        )
        self.db.add(usuario)
        self.db.commit()
        return usuario

    def _reserva(self, usuario, dias, status="ativa"):
        inicio = datetime(2030, 1, 1, 10) + timedelta(days=dias)
        reserva = Reserva(
            usuario_id=usuario.id,
            sala_id=self.sala.id,
            inicio=inicio,
            fim=inicio + timedelta(hours=1),
            status=status,
        )
        self.db.add(reserva)
        self.db.commit()
        return reserva

    def _status(self, reserva):
        self.db.expire_all()
        return self.db.get(Reserva, reserva.id).status


class TestConsultaReservas(BaseReservas):
    def test_usuario_com_reservas(self):
        codigo, corpo = requisitar("GET", "/reservas/minhas", gerar_token(self.dono.id))
        self.assertEqual(codigo, 200)
        self.assertEqual(
            [r["id"] for r in corpo],
            [self.reserva_antes.id, self.reserva_depois.id, self.reserva_cancelada.id],
        )
        self.assertEqual(
            set(corpo[0]),
            {"id", "usuario_id", "sala_id", "inicio", "fim", "status"},
        )

    def test_usuario_sem_reservas(self):
        codigo, corpo = requisitar(
            "GET", "/reservas/minhas", gerar_token(self.sem_reservas.id)
        )
        self.assertEqual((codigo, corpo), (200, []))

    def test_nao_aparecem_reservas_de_outros(self):
        codigo, corpo = requisitar("GET", "/reservas/minhas", gerar_token(self.outro.id))
        self.assertEqual(codigo, 200)
        self.assertEqual([r["id"] for r in corpo], [self.reserva_alheia.id])

    def test_nao_autenticado(self):
        agora = datetime.now(timezone.utc)
        expirado = jwt.encode(
            {
                "sub": str(self.dono.id),
                "iat": agora - timedelta(hours=2),
                "exp": agora - timedelta(hours=1),
            },
            SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )
        casos = {
            "sem token": None,
            "token invalido": "nao-e-um-token",
            "token expirado": expirado,
            "usuario inexistente": gerar_token(9999),
            "usuario inativo": gerar_token(self.inativo.id),
        }
        for nome, token in casos.items():
            with self.subTest(nome):
                codigo, corpo = requisitar("GET", "/reservas/minhas", token)
                self.assertEqual(codigo, 401)
                self.assertEqual(
                    corpo["detail"], "Não autenticado. Faça login para continuar."
                )


class TestCancelamentoReservas(BaseReservas):
    def _cancelar(self, reserva_id, usuario=None):
        token = None if usuario is None else gerar_token(usuario.id)
        return requisitar("DELETE", f"/reservas/{reserva_id}", token)

    def test_proprietario_cancela(self):
        codigo, corpo = self._cancelar(self.reserva_antes.id, self.dono)
        self.assertEqual(codigo, 200)
        self.assertEqual(corpo["status"], "cancelada")
        self.assertEqual(self._status(self.reserva_antes), "cancelada")
        self.assertEqual(self.db.query(Reserva).count(), 4)
        self.assertEqual(self._status(self.reserva_depois), "ativa")
        self.assertEqual(self._status(self.reserva_alheia), "ativa")

    def test_reserva_de_outro_usuario(self):
        codigo, corpo = self._cancelar(self.reserva_alheia.id, self.dono)
        self.assertEqual(codigo, 403)
        self.assertEqual(
            corpo["detail"], "Você não tem permissão para cancelar esta reserva."
        )
        self.assertEqual(self._status(self.reserva_alheia), "ativa")

    def test_reserva_inexistente(self):
        codigo, corpo = self._cancelar(9999, self.dono)
        self.assertEqual(codigo, 404)
        self.assertEqual(corpo["detail"], "Reserva não encontrada.")

    def test_reserva_ja_cancelada(self):
        codigo, corpo = self._cancelar(self.reserva_cancelada.id, self.dono)
        self.assertEqual(codigo, 409)
        self.assertEqual(corpo["detail"], "Esta reserva já está cancelada.")

    def test_nao_autenticado(self):
        codigo, _ = self._cancelar(self.reserva_antes.id)
        self.assertEqual(codigo, 401)
        self.assertEqual(self._status(self.reserva_antes), "ativa")

    def test_id_fora_do_intervalo(self):
        for reserva_id in (0, -1, 2**63):
            with self.subTest(reserva_id=reserva_id):
                codigo, _ = self._cancelar(reserva_id, self.dono)
                self.assertEqual(codigo, 422)


if __name__ == "__main__":
    unittest.main()
