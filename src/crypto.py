
import os
import base64
from pathlib import Path

from dotenv import load_dotenv
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# Находим корневую папку проекта
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Загружаем настройки из .env
load_dotenv(PROJECT_ROOT / ".env")

# Получаем ключ шифрования
KEY_STRING = os.getenv("ENCRYPTION_KEY")

if not KEY_STRING:
    raise RuntimeError("ENCRYPTION_KEY is not set in .env")


# Декодируем Base64 в исходные байты
try:
    KEY = base64.b64decode(
        KEY_STRING.encode("ascii"),
        altchars=b"-_",
        validate=True
    )
except Exception as exc:
    raise RuntimeError("Invalid ENCRYPTION_KEY format") from exc


# Проверяем длину ключа AES-256
if len(KEY) != 32:
    raise ValueError("AES-256 key must contain exactly 32 bytes")


def encrypt_data(data: str | None) -> bytes | None:
    """
    Шифрует текст с помощью AES-256-GCM.
    Возвращает nonce + ciphertext + authentication tag.
    """

    if data is None or data == "":
        return None

    # Генерируем новый случайный nonce
    nonce = os.urandom(12)

    # Создаём объект AES-GCM
    aesgcm = AESGCM(KEY)

    # Шифруем текст
    ciphertext = aesgcm.encrypt(
        nonce,
        data.encode("utf-8"),
        None
    )

    # Объединяем nonce и зашифрованные данные
    return nonce + ciphertext


def decrypt_data(encrypted_data: bytes | None) -> str | None:
    """
    Расшифровывает данные AES-256-GCM.
    """

    if encrypted_data is None:
        return None

    encrypted_data = bytes(encrypted_data)

    # Минимум: 12 байт nonce + 16 байт authentication tag
    if len(encrypted_data) < 28:
        raise ValueError("Encrypted data is too short")

    # Извлекаем nonce
    nonce = encrypted_data[:12]

    # Извлекаем ciphertext вместе с тегом
    ciphertext = encrypted_data[12:]

    # Расшифровываем
    aesgcm = AESGCM(KEY)

    decrypted = aesgcm.decrypt(
        nonce,
        ciphertext,
        None
    )

    return decrypted.decode("utf-8")
