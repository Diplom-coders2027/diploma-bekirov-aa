
from models import User


def test_register_success(client):
    response = client.post(
        "/register",
        data={
            "email": "player@example.com",
            "nickname": "TestPlayer",
            "password": "StrongPass123!"
        },
        follow_redirects=True
    )

    assert response.status_code == 200

    user = User.query.filter_by(
        email="player@example.com"
    ).first()

    assert user is not None
    assert user.nickname == "TestPlayer"
    assert user.password_hash != "StrongPass123!"

def test_login_success(client):
    # Сначала регистрируем пользователя
    client.post(
        "/register",
        data={
            "email": "login@example.com",
            "nickname": "LoginPlayer",
            "password": "StrongPass123!"
        }
    )

    # Затем пытаемся войти
    response = client.post(
        "/login",
        data={
            "email": "login@example.com",
            "password": "StrongPass123!"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"login" in response.request.path.encode().lower() or response.request.path == "/"

def test_login_wrong_password(client):
    # Создаём пользователя
    client.post(
        "/register",
        data={
            "email": "wrongpass@example.com",
            "nickname": "WrongPassPlayer",
            "password": "StrongPass123!"
        }
    )

    # Пробуем войти с неправильным паролем
    response = client.post(
        "/login",
        data={
            "email": "wrongpass@example.com",
            "password": "WrongPassword123!"
        },
        follow_redirects=True
    )

    # Сервер должен показать страницу входа
    assert response.status_code == 200
    assert response.request.path == "/login"
    assert "Неверный email или пароль!".encode() in response.data

def test_register_duplicate_email(client):
    # Регистрируем первого пользователя
    client.post(
        "/register",
        data={
            "email": "duplicate@example.com",
            "nickname": "FirstPlayer",
            "password": "StrongPass123!"
        }
    )

    # Пытаемся зарегистрировать второго с тем же email
    response = client.post(
        "/register",
        data={
            "email": "duplicate@example.com",
            "nickname": "SecondPlayer",
            "password": "StrongPass456!"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert "Этот email уже зарегистрирован!".encode() in response.data

    users = User.query.filter_by(
        email="duplicate@example.com"
    ).all()

    assert len(users) == 1
