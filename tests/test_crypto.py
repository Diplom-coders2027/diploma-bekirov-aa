
import pytest

from src.crypto import encrypt_data, decrypt_data


def test_encrypt_and_decrypt():
    original_text = "my_telegram_contact"

    encrypted = encrypt_data(original_text)
    decrypted = decrypt_data(encrypted)

    assert encrypted != original_text.encode("utf-8")
    assert decrypted == original_text


def test_encrypt_empty_data():
    assert encrypt_data(None) is None
    assert encrypt_data("") is None


def test_decrypt_empty_data():
    assert decrypt_data(None) is None


def test_decrypt_invalid_data():
    with pytest.raises(ValueError):
        decrypt_data(b"too_short")
