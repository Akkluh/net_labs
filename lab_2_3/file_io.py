import base64

CHUNK_SIZE = 64 * 1024
MAX_DATA_LINE = 4 * ((CHUNK_SIZE + 2) // 3) + 7

def read_exact(file, size):
    data = file.read(size)
    if len(data) != size:
        raise OSError("Неожиданный конец файла")
    return data
def read_chunks(file, size):
    remaining = size
    while remaining > 0:
        chunk_size = min(CHUNK_SIZE, remaining)
        chunk = read_exact(file, chunk_size)
        remaining -= len(chunk)
        yield chunk
def send_file(sock, file, size):
    for chunk in read_chunks(file, size):
        encoded = base64.b64encode(chunk)
        sock.sendall(b"data " + encoded + b"\n")
def receive_file(reader, file, size):
    remaining = size
    while remaining > 0:
        line = reader.readline(MAX_DATA_LINE + 1)
        if not line:
            raise OSError("Соединение прервано")
        if len(line) > MAX_DATA_LINE:
            raise OSError("Слишком большой блок данных")
        if not line.endswith(b"\n"):
            raise OSError("Неполная строка данных")
        if not line.startswith(b"data "):
            raise OSError("Некорректный формат блока")
        encoded = line[5:].rstrip(b"\r\n")

        try:
            chunk = base64.b64decode(encoded, validate=True)
        except ValueError as error:
            raise OSError("Некорректный Base64") from error
        expected_size = min(CHUNK_SIZE, remaining)
        if len(chunk) != expected_size:
            raise OSError("Некорректный размер блока")
        file.write(chunk)
        remaining -= len(chunk)