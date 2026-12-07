# Подключаем PBKDF2 для вывода ключей из пароля
import hashlib
# Используем HMAC для вычисления и проверки тега целостности
import hmac
# Получаем случайные соль и nonce через secrets
import secrets
# Кодируем двоичные результаты в Base64 для передачи в виде текста
import base64
# Используем общую реализацию ChaCha20 для шифрования и дешифрования
from chacha20 import chacha20
# Функция для генерации ключей шифрования и HMAC из пароля и соли
def derive_key(password, salt):
    # Отклоняем пустой пароль перед вычислением ключей
    if not password:
        raise ValueError("Пароль не может быть пустым")
    # Используем PBKDF2 для генерации ключей шифрования и HMAC
    material = hashlib.pbkdf2_hmac('sha256', password.encode("utf-8"), salt, 600_000, dklen=64)
    # Разделяем материал на ключ шифрования и ключ HMAC
    enscryption_key = material[:32]
    mac_key = material[32:]
    # Возвращаем ключ шифрования и отдельный ключ для HMAC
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
    # Добавляем 32-байтовый тег в конец сообщения
    return body + tag
# Функция для дешифрования данных с использованием ChaCha20 и проверки HMAC
def decrypt_bytes(data, password):
    # Проверяем, что помещаются соль, nonce и тег, даже если шифртекст пуст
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
    # Сравниваем вычисленный тег с полученным через compare_digest
    if not hmac.compare_digest(expected_tag, tag):
        raise ValueError("Неверный пароль или поврежденные данные")
    # Дешифруем данные только после успешной проверки тега
    return chacha20(ciphertext, key, nonce)
# Функции для шифрования и дешифрования текста с использованием base64
def encrypt_text(message, password):
    # Преобразуем исходную строку в байты UTF-8
    data = message.encode("utf-8")
    # Шифруем байты и добавляем служебные данные и тег
    encrypted = encrypt_bytes(data, password)
    # Возвращаем содержимое в виде строки Base64 из символов ASCII
    return base64.b64encode(encrypted).decode("ascii")
# Восстановление текста из зашифрованной строки Base64
def decrypt_text(message, password):
    # Декодируем Base64 со строгой проверкой формата
    encrypted = base64.b64decode(message, validate=True)
    # Проверяем тег и дешифруем полученные байты
    decrypted = decrypt_bytes(encrypted, password)
    # Восстанавливаем исходную строку из байтов UTF-8
    return decrypted.decode("utf-8")