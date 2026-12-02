
import pytest


def dados_sala():
    return {
        "nome": "Laboratorio de Teste",
        "tipo": "laboratorio",
        "descricao": "Sala utilizada para testes",
        "capacidade": 30
    }


def test_criar_sala_valida(client):
    resposta = client.post(
        "/salas/",
        json=dados_sala()
    )

    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "Laboratorio de Teste"
    assert resposta.json()["capacidade"] == 30


def test_listar_salas(client):
    client.post("/salas/", json=dados_sala())

    resposta = client.get("/salas/")

    assert resposta.status_code == 200
    assert len(resposta.json()) == 1


def test_buscar_sala_existente(client):
    criacao = client.post("/salas/", json=dados_sala())
    sala_id = criacao.json()["id"]

    resposta = client.get(f"/salas/{sala_id}")

    assert resposta.status_code == 200
    assert resposta.json()["id"] == sala_id


def test_buscar_sala_inexistente(client):
    resposta = client.get("/salas/9999")

    assert resposta.status_code == 404


def test_atualizar_sala(client):
    criacao = client.post("/salas/", json=dados_sala())
    sala_id = criacao.json()["id"]

    resposta = client.patch(
        f"/salas/{sala_id}",
        json={"nome": "Laboratorio Atualizado"}
    )

    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "Laboratorio Atualizado"


def test_atualizar_sala_inexistente(client):
    resposta = client.patch(
        "/salas/9999",
        json={"nome": "Nova Sala"}
    )

    assert resposta.status_code == 404


@pytest.mark.parametrize("alteracao", [
    {"nome": "A"},
    {"tipo": "biblioteca"},
    {"capacidade": 0},
    {"capacidade": -5},
    {"campo_inexistente": "valor"}
])
def test_atualizar_sala_com_dados_invalidos(client, alteracao):
    criacao = client.post("/salas/", json=dados_sala())
    sala_id = criacao.json()["id"]

    resposta = client.patch(
        f"/salas/{sala_id}",
        json=alteracao
    )

    assert resposta.status_code == 422


def test_criar_sala_com_capacidade_invalida(client):
    dados = dados_sala()
    dados["capacidade"] = 0

    resposta = client.post("/salas/", json=dados)

    assert resposta.status_code == 422


def test_criar_sala_com_tipo_invalido(client):
    dados = dados_sala()
    dados["tipo"] = "biblioteca"

    resposta = client.post("/salas/", json=dados)

    assert resposta.status_code == 422


def test_excluir_sala(client):
    criacao = client.post("/salas/", json=dados_sala())
    sala_id = criacao.json()["id"]

    resposta = client.delete(f"/salas/{sala_id}")

    assert resposta.status_code == 204

    # A exclusão é lógica: a sala deixa de aparecer nas consultas.
    busca = client.get(f"/salas/{sala_id}")
    assert busca.status_code == 404


def test_sala_excluida_nao_aparece_na_listagem(client):
    client.post("/salas/", json=dados_sala())

    criacao = client.post(
        "/salas/",
        json={
            "nome": "Sala Secundaria",
            "tipo": "sala",
            "capacidade": 20
        }
    )

    sala_id = criacao.json()["id"]

    client.delete(f"/salas/{sala_id}")

    resposta = client.get("/salas/")

    assert resposta.status_code == 200
    assert len(resposta.json()) == 1
