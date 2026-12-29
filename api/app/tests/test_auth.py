from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_db
from app.models.user import User
from app.routers import auth


@pytest.fixture()
def auth_client(db_session: Session, seed_data: dict[str, object]) -> Generator[TestClient, None, None]:
    """TestClient sem override de get_current_user, para testar JWT/cookie e RBAC reais."""
    app = FastAPI()
    app.include_router(auth.router)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client


def _login(client: TestClient, email: str, senha: str):
    return client.post('/api/auth/login', json={'email': email, 'senha': senha})


def test_me_sem_autenticacao_retorna_401(auth_client: TestClient):
    response = auth_client.get('/api/auth/me')
    assert response.status_code == 401


def test_me_autenticado_via_cookie_http_only(auth_client: TestClient):
    login_response = _login(auth_client, 'solicitante@local', 'Solicitante123!')
    assert login_response.status_code == 200
    assert 'HttpOnly' in login_response.headers.get('set-cookie', '')

    me_response = auth_client.get('/api/auth/me')
    assert me_response.status_code == 200
    assert me_response.json()['email'] == 'solicitante@local'
    assert me_response.json()['role'] == 'SOLICITANTE'


def test_me_autenticado_via_bearer_token(auth_client: TestClient):
    login_response = _login(auth_client, 'responsavel@local', 'Responsavel123!')
    assert login_response.status_code == 200
    token = login_response.json()['access_token']
    auth_client.cookies.clear()

    me_response = auth_client.get(
        '/api/auth/me',
        headers={'Authorization': f'Bearer {token}'},
    )
    assert me_response.status_code == 200
    assert me_response.json()['email'] == 'responsavel@local'


def test_logout_espelha_http_only_e_remove_cookie(auth_client: TestClient):
    assert _login(auth_client, 'admin@local', 'Admin123!').status_code == 200

    logout_response = auth_client.post('/api/auth/logout')
    assert logout_response.status_code == 200
    set_cookie = logout_response.headers.get('set-cookie', '')
    assert 'HttpOnly' in set_cookie
    assert 'access_token' not in auth_client.cookies


def test_alterar_senha_usuario_comum_e_validacoes(auth_client: TestClient, db_session: Session, seed_data: dict[str, object]):
    solicitante: User = seed_data['solicitante']  # type: ignore[assignment]
    solicitante.needs_password_change = True
    db_session.commit()

    assert _login(auth_client, 'solicitante@local', 'Solicitante123!').status_code == 200

    # Senha atual errada
    resp_errada = auth_client.post(
        '/api/auth/alterar-senha',
        json={'senha_atual': 'errada', 'nova_senha': 'NovaSenha123!'},
    )
    assert resp_errada.status_code == 400

    # Nova senha igual à atual
    resp_igual = auth_client.post(
        '/api/auth/alterar-senha',
        json={'senha_atual': 'Solicitante123!', 'nova_senha': 'Solicitante123!'},
    )
    assert resp_igual.status_code == 400

    # Alteração válida
    resp_ok = auth_client.post(
        '/api/auth/alterar-senha',
        json={'senha_atual': 'Solicitante123!', 'nova_senha': 'NovaSenha123!'},
    )
    assert resp_ok.status_code == 200

    db_session.refresh(solicitante)
    assert solicitante.needs_password_change is False

    # Senha antiga não funciona mais; nova funciona
    auth_client.cookies.clear()
    assert _login(auth_client, 'solicitante@local', 'Solicitante123!').status_code == 401
    assert _login(auth_client, 'solicitante@local', 'NovaSenha123!').status_code == 200


def test_bloqueio_por_tentativas_e_desbloqueio_pelo_admin(auth_client: TestClient, db_session: Session, seed_data: dict[str, object]):
    solicitante: User = seed_data['solicitante']  # type: ignore[assignment]

    for _ in range(5):
        resp = _login(auth_client, 'solicitante@local', 'senha-errada')
        assert resp.status_code == 401

    db_session.refresh(solicitante)
    assert solicitante.is_locked is True

    # Mesmo com a senha correta, continua bloqueado
    resp_bloqueado = _login(auth_client, 'solicitante@local', 'Solicitante123!')
    assert resp_bloqueado.status_code == 403

    # Admin desbloqueia o usuário
    assert _login(auth_client, 'admin@local', 'Admin123!').status_code == 200
    unlock_resp = auth_client.post(f'/api/auth/users/{solicitante.id}/unlock')
    assert unlock_resp.status_code == 200

    db_session.refresh(solicitante)
    assert solicitante.is_locked is False
    assert solicitante.failed_login_attempts == 0

    auth_client.cookies.clear()
    assert _login(auth_client, 'solicitante@local', 'Solicitante123!').status_code == 200


def test_rbac_endpoints_restritos_a_admin(auth_client: TestClient, seed_data: dict[str, object]):
    solicitante: User = seed_data['solicitante']  # type: ignore[assignment]
    admin: User = seed_data['admin']  # type: ignore[assignment]

    # Solicitante recebe 403 nas rotas de admin
    assert _login(auth_client, 'solicitante@local', 'Solicitante123!').status_code == 200
    assert auth_client.get('/api/auth/users').status_code == 403
    assert auth_client.post(
        '/api/auth/register',
        json={'nome': 'Novo', 'email': 'novo@local', 'role': 'SOLICITANTE', 'senha': 'Senha123!'},
    ).status_code == 403
    assert auth_client.post(f'/api/auth/users/{solicitante.id}/unlock').status_code == 403

    # Admin acessa normalmente e não pode excluir a si mesmo
    auth_client.cookies.clear()
    assert _login(auth_client, 'admin@local', 'Admin123!').status_code == 200
    assert auth_client.get('/api/auth/users').status_code == 200
    assert auth_client.post(
        '/api/auth/register',
        json={'nome': 'Novo User', 'email': 'novo@local', 'role': 'SOLICITANTE', 'senha': 'Senha123!'},
    ).status_code == 200
    assert auth_client.delete(f'/api/auth/users/{admin.id}').status_code == 400


def test_settings_rejeita_jwt_secret_inseguro():
    with pytest.raises(ValidationError):
        Settings(JWT_SECRET='trocar_isto')
    with pytest.raises(ValidationError):
        Settings(JWT_SECRET='   ')
    with pytest.raises(ValidationError):
        Settings(JWT_SECRET='curto-demais')
    ok = Settings(JWT_SECRET='a' * 32)
    assert ok.JWT_SECRET == 'a' * 32
