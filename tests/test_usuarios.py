
import pytest

from app.models import Usuario
from app.security import verificar_senha


def dados_usuario():
    return {
        "nome": "Usuario Teste",
        "email": "teste@example.com",
        "senha": "SenhaTeste123"
    }


def test_cadastrar_usuario_valido(client):
    resposta = client.post(
        "/usuarios/",
        json=dados_usuario()
    )

    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "Usuario Teste"
    assert resposta.json()["email"] == "teste@example.com"


def test_resposta_nao_expoe_senha(client):
    resposta = client.post(
        "/usuarios/",
        json=dados_usuario()
    )

    assert resposta.status_code == 201
    assert "senha" not in resposta.json()
    assert "senha_hash" not in resposta.json()


def test_senha_e_armazenada_com_hash(client, db_session):
    senha = "SenhaTeste123"

    client.post(
        "/usuarios/",
        json={
            "nome": "Usuario Teste",
            "email": "teste@example.com",
            "senha": senha
        }
    )

    usuario = db_session.query(Usuario).filter_by(
        email="teste@example.com"
    ).one()

    assert usuario.senha_hash != senha
    assert verificar_senha(senha, usuario.senha_hash)


def test_email_duplicado(client):
    dados = dados_usuario()

    primeira = client.post("/usuarios/", json=dados)
    segunda = client.post("/usuarios/", json=dados)

    assert primeira.status_code == 201
    assert segunda.status_code == 409


@pytest.mark.parametrize("dados", [
    {
        "nome": "",
        "email": "teste@example.com",
        "senha": "SenhaTeste123"
    },
    {
        "nome": "Usuario Teste",
        "email": "email-invalido",
        "senha": "SenhaTeste123"
    },
    {
        "nome": "Usuario Teste",
        "email": "teste@example.com",
        "senha": "123"
    },
    {
        "nome": "Usuario Teste",
        "email": "teste@example.com",
        "senha": "SenhaTeste123",
        "admin": True
    }
])
def test_cadastro_com_dados_invalidos(client, dados):
    resposta = client.post(
        "/usuarios/",
        json=dados
    )

    assert resposta.status_code == 422
