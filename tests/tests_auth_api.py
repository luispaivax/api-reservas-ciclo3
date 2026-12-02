
def criar_usuario(client):
    return client.post(
        "/usuarios/",
        json={
            "nome": "Usuario Teste",
            "email": "teste@example.com",
            "senha": "SenhaTeste123"
        }
    )


def test_login_http_com_credenciais_validas(client):
    cadastro = criar_usuario(client)
    assert cadastro.status_code == 201

    resposta = client.post(
        "/auth/login",
        json={
            "email": "teste@example.com",
            "senha": "SenhaTeste123"
        }
    )

    assert resposta.status_code == 200
    assert "access_token" in resposta.json()
    assert resposta.json()["token_type"] == "bearer"


def test_login_http_com_senha_incorreta(client):
    criar_usuario(client)

    resposta = client.post(
        "/auth/login",
        json={
            "email": "teste@example.com",
            "senha": "SenhaErrada123"
        }
    )

    assert resposta.status_code == 401


def test_login_http_com_usuario_inexistente(client):
    resposta = client.post(
        "/auth/login",
        json={
            "email": "inexistente@example.com",
            "senha": "SenhaTeste123"
        }
    )

    assert resposta.status_code == 401


def test_login_http_sem_dados_obrigatorios(client):
    resposta = client.post(
        "/auth/login",
        json={
            "email": "teste@example.com"
        }
    )

    assert resposta.status_code == 422
