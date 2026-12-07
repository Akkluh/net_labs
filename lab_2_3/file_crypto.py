# Подключаем HMAC для проверки целостности заголовка и содержимого
import hmac
# Генерируем случайные значения для каждого зашифрованного файла
import secrets

# Используем ChaCha20 для обработки отдельных блоков файла
from chacha20 import chacha20
# Получаем два ключа из пароля и соли
from crypto_utils import derive_key
# Читаем заголовок целиком, а содержимое файла порциями
from file_io import read_exact, read_chunks

# Сигнатура, по которой распознаём формат зашифрованного файла
MAGIC = b"CCF1"

# Размеры соли, префикса nonce и тега HMAC в байтах
SALT_SIZE = 16
PREFIX_SIZE = 4
TAG_SIZE = 32

# В заголовок входят сигнатура, соль и префикс nonce
HEADER_SIZE = len(MAGIC) + SALT_SIZE + PREFIX_SIZE
# Служебная часть файла включает заголовок и тег в конце
OVERHEAD = HEADER_SIZE + TAG_SIZE

# Функция для формирования nonce отдельного блока файла
def make_nonce(prefix, index):
    # Соединяем четырёхбайтовый префикс с восьмибайтовым номером блока
    return prefix + index.to_bytes(8, "big")


# Функция для потокового шифрования файла и записи тега HMAC
def encrypt_file(source, destination, size, password):
    # Генерируем служебные параметры
    salt = secrets.token_bytes(SALT_SIZE)
    prefix = secrets.token_bytes(PREFIX_SIZE)

    # Формируем два ключа
    # Метка file-v1 отличает вывод ключей для файлов от вывода ключей для текста
    key, mac_key = derive_key(
        password,
        b"file-v1:" + salt
    )
    # Создаём и записываем заголовок
    header = MAGIC + salt + prefix
    # Записываем заголовок перед зашифрованным содержимым
    destination.write(header)
    # Начинаем вычисление HMAC
    mac = hmac.new(mac_key, header, "sha256")
    # Последовательно шифруем части файла
    for index, chunk in enumerate(
        read_chunks(source, size)
    ):
        # Получаем отдельный nonce из префикса и номера текущего блока
        nonce = make_nonce(prefix, index)
        # Шифруем очередную порцию исходного файла
        ciphertext = chacha20(chunk, key, nonce)
        # Обновляем HMAC по зашифрованным байтам
        mac.update(ciphertext)
        # Сразу записываем зашифрованный блок в выходной файл
        destination.write(ciphertext)

    # Записываем итоговый тег
    destination.write(mac.digest())

# Функция для проверки целостности и дешифрования файла
def decrypt_file(source, destination, size, password):
    # Проверяем минимальный размер
    if size < OVERHEAD:
        raise ValueError("Некорректный размер файла")
    # Читаем заголовок
    header = read_exact(source, HEADER_SIZE)
    # Проверяем сигнатуру перед чтением остальных полей заголовка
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
    # Читаем шифртекст порциями, чтобы проверить весь файл без загрузки в память
    for chunk in read_chunks(
        source, ciphertext_size
    ):
        mac.update(chunk)
    # Считываем тег, записанный после последнего блока
    tag = read_exact(source, TAG_SIZE)
    # При несовпадении тегов прерываем обработку до записи открытых данных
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
        # Воссоздаём nonce по тому же номеру блока, что и при шифровании
        nonce = make_nonce(prefix, index)
        # Восстанавливаем исходные байты блока с помощью ChaCha20
        plaintext = chacha20(chunk, key, nonce)
        # Последовательно записываем дешифрованные блоки
        destination.write(plaintext)