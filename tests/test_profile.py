
from models import User


def register_and_login(client):
    client.post(
        "/register",
        data={
            "email": "profile@example.com",
            "nickname": "ProfilePlayer",
            "password": "StrongPass123!"
        }
    )

    client.post(
        "/login",
        data={
            "email": "profile@example.com",
            "password": "StrongPass123!"
        }
    )


def test_profile_requires_login(client):
    response = client.get("/profile")

    assert response.status_code == 302
    assert "/login" in response.location


def test_profile_update(client):
    register_and_login(client)

    response = client.post(
        "/profile",
        data={
            "mmr": "4500",
            "age": "20",
            "roles": "Support",
            "timezone": "Europe/Vilnius",
            "playtime": "Evenings",
            "has_mic": "on",
            "telegram": "@test_player",
            "discord": "test_player"
        }
    )

    assert response.status_code == 302

    user = User.query.filter_by(
        email="profile@example.com"
    ).first()

    assert user.mmr == 4500
    assert user.roles == "Support"
    assert user.has_mic is True

    # Контакты должны храниться в зашифрованном виде
    assert user.telegram != b"@test_player"
    assert user.discord != b"test_player"

def test_profile_rejects_negative_mmr(client):
    register_and_login(client)

    response = client.post(
        "/profile",
        data={
            "mmr": "-100",
            "age": "20"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert "MMR не может быть отрицательным!".encode() in response.data

    user = User.query.filter_by(
        email="profile@example.com"
    ).first()

    assert user.mmr == 0

def test_profile_rejects_invalid_age(client):
    register_and_login(client)

    response = client.post(
        "/profile",
        data={
            "mmr": "1000",
            "age": "10"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert "Укажите допустимый возраст от 13 до 100 лет!".encode() in response.data