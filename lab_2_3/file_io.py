# Используем Base64 для передачи двоичных блоков в строках протокола
import base64

# Размер порции файла до кодирования в Base64
CHUNK_SIZE = 64 * 1024
# Учитываем длину Base64, маркер data и перевод строки CRLF
MAX_DATA_LINE = 4 * ((CHUNK_SIZE + 2) // 3) + 7

# Функция для чтения заданного количества байтов из файла
def read_exact(file, size):
    # Запрашиваем ровно столько байтов, сколько нужно для текущего блока или поля
    data = file.read(size)
    # Обнаруживаем преждевременный конец файла по длине результата
    if len(data) != size:
        raise OSError("Неожиданный конец файла")
    return data
# Генератор блоков в пределах объявленного размера файла
def read_chunks(file, size):
    # Отслеживаем количество байтов, которое ещё предстоит прочитать
    remaining = size
    while remaining > 0:
        # Последний блок может быть меньше обычного
        chunk_size = min(CHUNK_SIZE, remaining)
        # Проверяем, что очередной блок прочитан полностью
        chunk = read_exact(file, chunk_size)
        # Уменьшаем остаток и передаём прочитанный блок вызывающему коду
        remaining -= len(chunk)
        yield chunk
# Функция для отправки файла последовательностью строк data
def send_file(sock, file, size):
    # Берём очередную порцию файла заданного размера
    for chunk in read_chunks(file, size):
        # Кодируем двоичные байты блока в Base64
        encoded = base64.b64encode(chunk)
        # Добавляем маркер блока и разделитель строк протокола
        sock.sendall(b"data " + encoded + b"\r\n")
# Функция для приёма файла объявленного размера
def receive_file(reader, file, size):
    # Считаем оставшиеся байты файла после декодирования
    remaining = size
    while remaining > 0:
        # Читаем до одного байта сверх лимита, чтобы обнаружить слишком длинную строку
        line = reader.readline(MAX_DATA_LINE + 1)
        # Пустое чтение до конца передачи означает, что соединение закрыто
        if not line:
            raise OSError("Соединение прервано")
        # Проверяем ограничение на длину строки с данными
        if len(line) > MAX_DATA_LINE:
            raise OSError("Слишком большой блок данных")
        # Проверяем, что строка получена целиком и заканчивается переводом строки
        if not line.endswith(b"\n"):
            raise OSError("Неполная строка данных")
        # Проверяем наличие маркера данных перед содержимым блока
        if line[:5].lower() != b"data ":
            raise OSError("Некорректный формат блока")
        # Убираем маркер data и завершающие символы перевода строки
        encoded = line[5:].rstrip(b"\r\n")

        # Декодируем Base64 со строгой проверкой допустимых символов и формата
        try:
            chunk = base64.b64decode(encoded, validate=True)
        # Передаём ошибку декодирования как ошибку чтения файла по сети
        except ValueError as error:
            raise OSError("Некорректный Base64") from error
        # Вычисляем ожидаемую длину блока с учётом остатка файла
        expected_size = min(CHUNK_SIZE, remaining)
        # Проверяем размер декодированного блока перед записью
        if len(chunk) != expected_size:
            raise OSError("Некорректный размер блока")
        # Записываем блок в файл и вычитаем его длину из остатка
        file.write(chunk)
        remaining -= len(chunk)