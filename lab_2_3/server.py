import json
from crypto_utils import encrypt_text, decrypt_text
import socket
import threading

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

# Функция для обработки подключений клиентов
def handle_client(client, address):
    print(f"Клиент подключился: {address}")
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
                print(f"{address}: команда {command}")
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
                    response = process_crypto_command(command, argument)
                else:
                    response = "error unknown command"
                send_message(client, response)
    except (OSError, UnicodeError) as error:
        print(f"Ошибка клиента {address}: {error}")
    finally:
        client.close()
        print(f"Клиент отключился: {address}")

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
