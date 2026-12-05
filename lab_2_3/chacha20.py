# ChaCha20 - реализация алгоритма шифрования
import struct
# Маска для 32-битных операций
MASK = 0xFFFFFFFF
# Функция для циклического сдвига влево
def rotate_left(value, shift):
    # Циклический сдвиг влево на shift битов
    return ((value << shift) | (value >> (32 - shift))) & MASK
# Функция для выполнения четверти раунда ChaCha20
def quarter_round(state, a, b, c, d):
    # Выполняем операции раунда ChaCha20
    state[a] = (state[a] + state[b]) & MASK
    state[d] = rotate_left(state[d] ^ state[a], 16)

    state[c] = (state[c] + state[d]) & MASK
    state[b] = rotate_left(state[b] ^ state[c], 12)

    state[a] = (state[a] + state[b]) & MASK
    state[d] = rotate_left(state[d] ^ state[a], 8)

    state[c] = (state[c] + state[d]) & MASK
    state[b] = rotate_left(state[b] ^ state[c], 7)

# Функция для генерации блока ключевого потока ChaCha20
def chacha20_block(key, counter, nonce):
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("Некорректный размер ключа или nonce")
    if not 0 <= counter <= MASK:
        raise ValueError("Переполнение счётчика")
    # Формируем начальное состояние
    initial = list(struct.unpack("<4I", b"expand 32-byte k"))
    # Добавляем ключ, счётчик и nonce в начальное состояние
    initial += list(struct.unpack("<8I", key))
    initial += [counter]
    initial += list(struct.unpack("<3I", nonce))

    # Копируем начальное состояние для модификации
    state = initial.copy()
    for i in range(10):  # 20 раундов (каждый раунд состоит из 2-х половин)
        # Раунд по столбцам
        quarter_round(state, 0, 4, 8, 12)
        quarter_round(state, 1, 5, 9, 13)
        quarter_round(state, 2, 6, 10, 14)
        quarter_round(state, 3, 7, 11, 15)
        # Раунд по диагоналям
        quarter_round(state, 0, 5, 10, 15)
        quarter_round(state, 1, 6, 11, 12)
        quarter_round(state, 2, 7, 8, 13)
        quarter_round(state, 3, 4, 9, 14)
    # Складываем начальное состояние с модифицированным
    result = [(a+b)&MASK for a, b in zip(initial, state)]
    # Преобразуем 16 чисел в 64 байта
    return struct.pack("<16I", *result)

# Функция для шифрования/дешифрования данных с использованием ChaCha20
def chacha20(data, key, nonce, counter=1):
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("Некорректный размер ключа или nonce")
    # Определяем количество блоков данных (каждый блок 64 байта)
    blocks = (len(data) + 63) // 64
    if not 0 <= counter <= MASK:
        raise ValueError("Переполнение счётчика")
    if counter + blocks > 2 ** 32:
        raise ValueError("Переполнение счётчика")
    # Инициализируем результат как пустой байтовый массив
    result = bytearray()
    # Проходим по каждому блоку данных и шифруем/дешифруем его
    for offset in range(0, len(data), 64):
        # Берём текущий блок данных (до 64 байт)
        block = data[offset:offset + 64]
        # Генерируем ключевой поток для текущего блока
        keystream = chacha20_block(key, counter, nonce)
        # Шифруем/дешифруем блок данных с помощью XOR с ключевым потоком
        encrypted_block = bytes(a ^ b for a, b in zip(block, keystream))
        # Добавляем зашифрованный блок в результат
        result.extend(encrypted_block)
        # Увеличиваем счётчик для следующего блока
        counter += 1
    return bytes(result)
if __name__ == "__main__":
    key = bytes(range(32))
    nonce = bytes(12)

    message = "Привет, мир!".encode("utf-8")

    encrypted = chacha20(message, key, nonce)

    decrypted = chacha20(encrypted, key, nonce)

    print("Исходное:", message.decode("utf-8"))
    print("Зашифрованное:", encrypted.hex())
    print("Дешифрованное:", decrypted.decode("utf-8"))

    assert message == decrypted