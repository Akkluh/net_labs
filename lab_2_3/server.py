import json
from crypto_utils import encrypt_text, decrypt_text
import socket
import threading
import tempfile
from file_crypto import encrypt_file, decrypt_file, OVERHEAD
from file_io import send_file, receive_file
import base64

HOST = "127.0.0.1"
PORT = 5000

# Функция для отправки сообщения на сервер
def send_message(client, message):
    # Отправляем сообщение на сервер, добавляя символ новой строки и кодируя его в UTF-8
    client.sendall((message + "\n").encode("utf-8"))

# Функция для обработки команд шифрования и дешифрования
def process_crypto_command(command, argument):
    # Проверяем, что аргумент содержит запятую для разделения сообщения и пароля
    if "," not in argument:
        return "error invalid command format"
    # Разделяем аргумент на сообщение и пароль, используя rsplit для разделения с конца строки
    message, password = argument.rsplit(",", 1)
    # Удаляем пробелы вокруг пароля и проверяем, что он не пустой
    password = password.strip()
    if not password:
        return "error empty password"
    try:
        # Обрабатываем команды шифрования и дешифрования
        if command == "encrypt":

            if message.startswith("@text:"):
                message = base64.b64decode(
                    message[6:],
                    validate=True
                ).decode("utf-8")

            result = encrypt_text(message, password)

            return "ok " + result
        elif command == "decrypt":
            result = decrypt_text(message, password)
            return "ok " + json.dumps(
                result,
                ensure_ascii=False
            )
    except ValueError:
        return "error invalid data or password"
    return "error unknown command"

def process_file_command(client, reader, command, argument, log=print):
    # Убираем маркер @file
    params = argument[6:]
    # Проверяем формат команды
    if "," not in params:
        send_message(client, "error invalid command format")
        return
    size_text, password = params.rsplit(",", 1)
    password = password.strip()
    if not password:
        send_message(client, "error empty password")
        return
    # Получаем размер входного файла
    try:
        size = int(size_text.strip())
        if size < 0:
            raise ValueError()
    except ValueError:
        send_message(client, "error invalid file size")
        return
    if command == "decrypt" and size < OVERHEAD:
        send_message(client, "error invalid file size")
        return
    # Создаём временные файлы
    with tempfile.TemporaryFile() as source, \
            tempfile.TemporaryFile() as destination:
        # Сообщаем клиенту о готовности
        send_message(client, "ready")
        # Получаем исходный файл
        receive_file(reader, source, size)
        # Возвращаемся к началу файла
        source.seek(0)
        try:
            if command == "encrypt":
                encrypt_file(
                    source, destination, size, password
                )
            elif command == "decrypt":
                decrypt_file(
                    source, destination, size, password
                )
        except ValueError:
            send_message(
                client,
                "error invalid data or password"
            )
            return
        # Получаем размер результата
        result_size = destination.tell()
        destination.seek(0)
        # Сообщаем размер результата клиенту
        send_message(
            client,
            f"ok file {result_size}"
        )
        # Отправляем обработанный файл
        send_file(client, destination, result_size)
        log(f"Файл обработан: {size} -> {result_size} байтов")

# Функция для обработки подключений клиентов
def handle_client(client, address, log=print):
    log(f"Клиент подключился: {address}")
    registered = False
    try:
        # Используем makefile для удобного чтения строк из сокета
        with client.makefile("rb") as reader:
            while True:
                # Читаем строку от клиента
                data = reader.readline()
                if not data:
                    break
                # Декодируем строку в UTF-8 и удаляем символы новой строки
                message = data.decode("utf-8").rstrip("\r\n")
                # Разделяем сообщение на команду и аргумент
                parts = message.split(maxsplit=1)
                if not parts:
                    continue
                command = parts[0].lower()
                argument = parts[1] if len(parts) > 1 else ""
                log(f"{address}: команда {command}")
                # Обрабатываем команды в зависимости от их типа
                if command == "hello":
                    if argument == "2":
                        registered = True
                        response = "hello variant 2"
                    else:
                        response = "error incorrect variant"
                elif not registered:
                    response = "error registration required"
                elif command == "bye":
                    if argument == "2":
                        send_message(client, "bye variant 2")
                        break
                    else:
                        response = "error incorrect variant"
                elif command == "echo":
                    response = argument
                elif command == "upper":
                    response = argument.upper()
                elif command in ("encrypt", "decrypt"):
                    if argument.startswith("@file "):
                        process_file_command(
                            client,
                            reader,
                            command,
                            argument,
                            log
                        )
                        continue
                    else:
                        response = process_crypto_command(
                            command,
                            argument
                        )
                else:
                    response = "error unknown command"
                send_message(client, response)
    except (OSError, UnicodeError) as error:
        log(f"Ошибка клиента {address}: {error}")
    finally:
        client.close()
        log(f"Клиент отключился: {address}")

# Функция для запуска сервера
def start_server():
    # Создаем сокет для сервера
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen(5)

    print(f"Сервер запущен на {HOST}:{PORT}")
    print("Ожидание подключений...")
    try:
        # Основной цикл для принятия подключений от клиентов
        while True:
            client, address = server.accept()
            thread = threading.Thread(
                target=handle_client,
                args=(client, address),
                daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\nСервер остановлен")
    finally:
        server.close()
if __name__ == "__main__":
    start_server()
