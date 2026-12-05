import hashlib
import hmac
import secrets
import base64
from chacha20 import chacha20
# Функция для генерации ключей шифрования и HMAC из пароля и соли
def derive_key(password, salt):
    if not password:
        raise ValueError("Пароль не может быть пустым")
    # Используем PBKDF2 для генерации ключей шифрования и HMAC
    material = hashlib.pbkdf2_hmac('sha256', password.encode("utf-8"), salt, 600_000, dklen=64)
    # Разделяем материал на ключ шифрования и ключ HMAC
    enscryption_key = material[:32]
    mac_key = material[32:]
    return enscryption_key, mac_key
# Функция для шифрования данных с использованием ChaCha20 и HMAC
def encrypt_bytes(data, password):
    # Генерируем случайные значения для соли и nonce
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    # Получаем ключи для шифрования и HMAC
    key, mac_key = derive_key(password, salt)
    # Шифруем данные с использованием ChaCha20
    ciphertext = chacha20(data, key, nonce)
    # Формируем тело сообщения: соль + nonce + зашифрованные данные
    body = salt + nonce + ciphertext
    # Вычисляем HMAC для проверки целостности
    tag = hmac.digest(mac_key, body, "sha256")
    return body + tag
# Функция для дешифрования данных с использованием ChaCha20 и проверки HMAC
def decrypt_bytes(data, password):
    if len(data) < 60:
        raise ValueError("Некорректные данные для дешифрования")
    # Разделяем данные на тело и тег HMAC
    body = data[:-32]
    tag = data[-32:]
    # Извлекаем соль, nonce и зашифрованные данные из тела
    salt = body[:16]
    nonce = body[16:28]
    ciphertext = body[28:]
    # Получаем ключи для шифрования и HMAC
    key, mac_key = derive_key(password, salt)
    # Проверяем HMAC для обеспечения целостности данных
    expected_tag = hmac.digest(mac_key, body, "sha256")
    if not hmac.compare_digest(expected_tag, tag):
        raise ValueError("Неверный пароль или поврежденные данные")
    return chacha20(ciphertext, key, nonce)
# Функции для шифрования и дешифрования текста с использованием base64
def encrypt_text(message, password):
    data = message.encode("utf-8")
    encrypted = encrypt_bytes(data, password)
    return base64.b64encode(encrypted).decode("ascii")
def decrypt_text(message, password):
    encrypted = base64.b64decode(message, validate=True)
    decrypted = decrypt_bytes(encrypted, password)
    return decrypted.decode("utf-8")