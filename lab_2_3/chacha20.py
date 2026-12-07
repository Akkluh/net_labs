# ChaCha20 - реализация алгоритма шифрования
# Используем struct для преобразования между байтами и 32-битными словами
import struct
# Маска для 32-битных операций
MASK = 0xFFFFFFFF
# Функция для циклического сдвига влево
def rotate_left(value, shift):
    # Циклический сдвиг влево на shift битов
    return ((value << shift) | (value >> (32 - shift))) & MASK
# Функция для выполнения четверти раунда ChaCha20
def quarter_round(state, a, b, c, d):
    # Складываем слова a и b по модулю 2**32, затем смешиваем a с d и выполняем сдвиг
    state[a] = (state[a] + state[b]) & MASK
    state[d] = rotate_left(state[d] ^ state[a], 16)

    # Прибавляем обновлённое слово d к c, затем смешиваем результат с b через XOR
    state[c] = (state[c] + state[d]) & MASK
    state[b] = rotate_left(state[b] ^ state[c], 12)

    # Повторяем смешивание слов a и d со сдвигом на 8 бит
    state[a] = (state[a] + state[b]) & MASK
    state[d] = rotate_left(state[d] ^ state[a], 8)

    # Завершаем четверть раунда обновлением слов c и b со сдвигом на 7 бит
    state[c] = (state[c] + state[d]) & MASK
    state[b] = rotate_left(state[b] ^ state[c], 7)

# Функция для генерации блока ключевого потока ChaCha20
def chacha20_block(key, counter, nonce):
    # Проверяем размеры 256-битного ключа и 96-битного nonce
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("Некорректный размер ключа или nonce")
    # Счётчик блока должен помещаться в одно беззнаковое 32-битное слово
    if not 0 <= counter <= MASK:
        raise ValueError("Переполнение счётчика")
    # Формируем начальное состояние
    initial = list(struct.unpack("<4I", b"expand 32-byte k"))
    # Добавляем ключ, счётчик и nonce в начальное состояние
    initial += list(struct.unpack("<8I", key))
    # Счётчик занимает одно слово после восьми слов ключа
    initial += [counter]
    # Читаем nonce как три 32-битных слова в порядке little-endian
    initial += list(struct.unpack("<3I", nonce))

    # Копируем начальное состояние для модификации
    state = initial.copy()
    for i in range(10):  # Каждая из 10 итераций включает раунд по столбцам и раунд по диагоналям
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
    # Проверяем параметры даже для пустого входа, когда блоки не генерируются
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("Некорректный размер ключа или nonce")
    # Определяем количество блоков данных (каждый блок 64 байта)
    blocks = (len(data) + 63) // 64
    # Проверяем начальное значение счётчика
    if not 0 <= counter <= MASK:
        raise ValueError("Переполнение счётчика")
    # Проверяем, что счётчика хватит на все блоки без переполнения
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
        # Добавляем обработанный блок в результат
        result.extend(encrypted_block)
        # Увеличиваем счётчик для следующего блока
        counter += 1
    # Возвращаем результат в виде неизменяемых байтов
    return bytes(result)
# Проверяем шифрование и обратное преобразование при прямом запуске файла
if __name__ == "__main__":
    # Задаём тестовые значения ключа и nonce
    key = bytes(range(32))
    nonce = bytes(12)

    # Кодируем тестовую строку в UTF-8 перед шифрованием
    message = "Привет, мир!".encode("utf-8")

    # Шифруем тестовое сообщение
    encrypted = chacha20(message, key, nonce)

    # Повторно применяем тот же ключевой поток, чтобы восстановить сообщение
    decrypted = chacha20(encrypted, key, nonce)

    # Выводим обе строки и показываем шифртекст в шестнадцатеричном виде
    print("Исходное:", message.decode("utf-8"))
    print("Зашифрованное:", encrypted.hex())
    print("Дешифрованное:", decrypted.decode("utf-8"))

    # Сравниваем исходные и восстановленные байты
    assert message == decrypted