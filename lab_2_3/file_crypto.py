import hmac
import secrets

from chacha20 import chacha20
from crypto_utils import derive_key
from file_io import read_exact, read_chunks

MAGIC = b"CCF1"

SALT_SIZE = 16
PREFIX_SIZE = 4
TAG_SIZE = 32

HEADER_SIZE = len(MAGIC) + SALT_SIZE + PREFIX_SIZE
OVERHEAD = HEADER_SIZE + TAG_SIZE

def make_nonce(prefix, index):
    return prefix + index.to_bytes(8, "big")


def encrypt_file(source, destination, size, password):
    # Генерируем служебные параметры
    salt = secrets.token_bytes(SALT_SIZE)
    prefix = secrets.token_bytes(PREFIX_SIZE)

    # Формируем два ключа
    key, mac_key = derive_key(
        password,
        b"file-v1:" + salt
    )
    # Создаём и записываем заголовок
    header = MAGIC + salt + prefix
    destination.write(header)
    # Начинаем вычисление HMAC
    mac = hmac.new(mac_key, header, "sha256")
    # Последовательно шифруем части файла
    for index, chunk in enumerate(
        read_chunks(source, size)
    ):
        nonce = make_nonce(prefix, index)
        ciphertext = chacha20(chunk, key, nonce)
        mac.update(ciphertext)
        destination.write(ciphertext)

    # Записываем итоговый тег
    destination.write(mac.digest())

def decrypt_file(source, destination, size, password):
    # Проверяем минимальный размер
    if size < OVERHEAD:
        raise ValueError("Некорректный размер файла")
    # Читаем заголовок
    header = read_exact(source, HEADER_SIZE)
    if not header.startswith(MAGIC):
        raise ValueError("Неизвестный формат файла")
    # Извлекаем соль и префикс nonce
    salt = header[4:20]
    prefix = header[20:24]
    # Определяем размер зашифрованного содержимого
    ciphertext_size = size - OVERHEAD
    # Восстанавливаем ключи
    key, mac_key = derive_key(
        password,
        b"file-v1:" + salt
    )
    # Первый проход: проверяем HMAC
    mac = hmac.new(mac_key, header, "sha256")
    for chunk in read_chunks(
        source, ciphertext_size
    ):
        mac.update(chunk)
    tag = read_exact(source, TAG_SIZE)
    if not hmac.compare_digest(mac.digest(), tag):
        raise ValueError(
            "Неверный пароль или повреждённый файл"
        )

    # Возвращаемся к началу зашифрованного содержимого
    source.seek(HEADER_SIZE)
    # Второй проход: дешифруем данные
    for index, chunk in enumerate(
        read_chunks(source, ciphertext_size)
    ):
        nonce = make_nonce(prefix, index)
        plaintext = chacha20(chunk, key, nonce)
        destination.write(plaintext)