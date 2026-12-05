import socket
import os
import tempfile
from pathlib import Path
from getpass import getpass
from file_io import send_file, receive_file

# Настройки сервера
HOST = "127.0.0.1"
PORT = 5000

# Функция для отправки сообщения на сервер
def send_message(client, message):
    client.sendall((message + "\n").encode("utf-8"))

def read_response(reader):
    data = reader.readline()
    if not data:
        raise OSError("Сервер закрыл соединение")
    if not data.endswith(b"\n"):
        raise OSError("Неполный ответ сервера")
    return data.decode("utf-8").rstrip("\r\n")


def transfer_file(client, reader, command,
                  source_path, destination_path, password):
    source_path = Path(source_path)
    destination_path = Path(destination_path)
    # Запрещаем использовать исходный файл как выходной
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Выберите другой выходной файл")
    if (
        not password
        or password != password.strip()
        or "," in password
        or "\n" in password
        or "\r" in password
    ):
        raise ValueError("Некорректный пароль")
    temp_path = None
    try:
        # Открываем исходный файл
        with source_path.open("rb") as source:
            # Определяем размер открытого файла
            size = os.fstat(source.fileno()).st_size
            # Создаём временный выходной файл
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=destination_path.parent,
                delete=False
            ) as destination:
                temp_path = Path(destination.name)
                # Отправляем команду серверу
                send_message(
                    client,
                    f"{command} @file {size}, {password}"
                )
                response = read_response(reader)
                if response.startswith("error "):
                    raise ValueError(response)
                if response != "ready":
                    raise OSError(
                        f"Неожиданный ответ сервера: "
                        f"ожидалось 'ready', получено {response!r}"
                    )
                # Загружаем исходный файл
                print("Отправка файла...")
                send_file(client, source, size)
                print("Ожидание обработки сервером...")
                response = read_response(reader)
                if response.startswith("error "):
                    raise ValueError(response)
                if not response.startswith("ok file "):
                    raise OSError("Некорректный ответ сервера")
                # Получаем размер результата
                try:
                    result_size = int(response[8:])
                    if result_size < 0:
                        raise ValueError()
                except ValueError:
                    raise OSError("Некорректный размер результата")
                # Получаем обработанный файл
                print("Получение результата...")
                receive_file(
                    reader, destination, result_size
                )
        # Сохраняем полностью полученный файл
        os.replace(temp_path, destination_path)
        print(f"Файл сохранён: {destination_path}")
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

# Функция для запуска клиента и обработки пользовательского ввода
def start_client():
    # Создаем сокет для подключения к серверу
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Подключаемся к серверу
        client.connect((HOST, PORT))
        print(f"Подключение к {HOST}:{PORT} успешно!")
        # Используем makefile для удобного чтения строк из сокета
        with client.makefile("rb") as reader:
            # Основной цикл для ввода команд пользователем
            while True:
                message = input("Введите команду: ")
                if not message.strip():
                    continue
                if message.strip().lower() in (
                    "encrypt_file", "decrypt_file"
                ):
                    command = message.strip().lower().split("_")[0]
                    source_path = input("Путь к исходному файлу: ")
                    destination_path = input(
                        "Путь для сохранения результата: "
                    )
                    password = getpass("Введите пароль: ")
                    try:
                        transfer_file(
                            client,
                            reader,
                            command,
                            source_path,
                            destination_path,
                            password
                        )
                    except ValueError as error:
                        print("Ошибка:", error)
                    continue
                # Отправляем команду на сервер
                send_message(client, message)
                # Читаем ответ от сервера
                data = reader.readline()
                if not data:
                    print("Сервер закрыл соединение")
                    break
                # Декодируем и выводим ответ сервера
                response = data.decode("utf-8").rstrip("\r\n")
                print("Ответ сервера:", response)
                if response == "bye variant 2":
                    break
    except (OSError, UnicodeError) as error:
        print("Ошибка:", error)
    finally:
        client.close()
        print("Соединение закрыто")

if __name__ == "__main__":
    start_client()
