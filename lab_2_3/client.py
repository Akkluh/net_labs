# Подключаем socket для обмена с сервером по TCP
import socket
# Используем os для определения размера файла и замены файла назначения
import os
# Храним принимаемый результат во временном файле
import tempfile
# Представляем пути к файлам объектами Path
from pathlib import Path
# Считываем пароль без отображения введённых символов
from getpass import getpass
# Используем общие функции передачи файлов по протоколу
from file_io import send_file, receive_file

# Настройки сервера
HOST = "127.0.0.1"
PORT = 5000

# Функция для отправки сообщения на сервер
def send_message(client, message):
    # Завершаем команду переводом строки и отправляем её в UTF-8
    client.sendall((message + "\n").encode("utf-8"))

# Функция для чтения полного ответа сервера
def read_response(reader):
    # Читаем одну строку из потока соединения
    data = reader.readline()
    # Пустой ответ означает, что сервер закрыл соединение
    if not data:
        raise OSError("Сервер закрыл соединение")
    # Проверяем, что строка пришла целиком и содержит завершающий перевод строки
    if not data.endswith(b"\n"):
        raise OSError("Неполный ответ сервера")
    # Декодируем ответ и удаляем только символы конца строки
    return data.decode("utf-8").rstrip("\r\n")


# Функция для отправки файла на обработку и сохранения результата
def transfer_file(client, reader, command,
                  source_path, destination_path, password):
    # Преобразуем входной и выходной пути в объекты Path
    source_path = Path(source_path)
    destination_path = Path(destination_path)
    # Запрещаем использовать исходный файл как выходной
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Выберите другой выходной файл")
    # Проверяем пароль с учётом разделителей протокола и обрезки пробелов на сервере
    if (
        not password
        or password != password.strip()
        or "," in password
        or "\n" in password
        or "\r" in password
    ):
        raise ValueError("Некорректный пароль")
    # Запоминаем путь к временному файлу только после его создания
    temp_path = None
    try:
        # Открываем исходный файл
        with source_path.open("rb") as source:
            # Определяем размер открытого файла
            size = os.fstat(source.fileno()).st_size
            # Создаём временный выходной файл
            with tempfile.NamedTemporaryFile(
                # Записываем двоичные данные и оставляем файл после закрытия для последующей замены
                mode="wb",
                # Создаём временный файл рядом с результатом, чтобы заменить его через os.replace
                dir=destination_path.parent,
                delete=False
            ) as destination:
                # Сохраняем путь для переноса результата или удаления при ошибке
                temp_path = Path(destination.name)
                # Отправляем команду серверу
                send_message(
                    client,
                    f"{command} @file {size}, {password}"
                )
                # Ждём разрешения сервера на отправку содержимого файла
                response = read_response(reader)
                # Передаём вызывающему коду сообщение об ошибке параметров
                if response.startswith("error "):
                    raise ValueError(response)
                # Любой другой ответ означает, что обмен пошёл не по протоколу
                if response != "ready":
                    raise OSError(
                        f"Неожиданный ответ сервера: "
                        f"ожидалось 'ready', получено {response!r}"
                    )
                # Загружаем исходный файл
                print("Отправка файла...")
                send_file(client, source, size)
                # После загрузки ждём служебную строку с результатом обработки
                print("Ожидание обработки сервером...")
                response = read_response(reader)
                # Сервер может вернуть ошибку уже после чтения исходного файла
                if response.startswith("error "):
                    raise ValueError(response)
                # Успешный ответ для файла начинается с ok file
                if not response.startswith("ok file "):
                    raise OSError("Некорректный ответ сервера")
                # Получаем размер результата
                try:
                    # Читаем число байтов после префикса ok file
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
    # После ошибки удаляем временный файл, если он был создан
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
        # Сообщаем пользователю, что TCP-соединение установлено
        print(f"Подключение к {HOST}:{PORT} успешно!")
        # Используем makefile для удобного чтения строк из сокета
        with client.makefile("rb") as reader:
            # Основной цикл для ввода команд пользователем
            while True:
                message = input("Введите команду: ")
                # Пропускаем пустой ввод и строки из одних пробелов
                if not message.strip():
                    continue
                # Обрабатываем файловые команды отдельно от обычных текстовых команд
                if message.strip().lower() in (
                    "encrypt_file", "decrypt_file"
                ):
                    # Убираем суффикс _file, чтобы получить команду encrypt или decrypt
                    command = message.strip().lower().split("_")[0]
                    # Запрашиваем пути к исходному и выходному файлам
                    source_path = input("Путь к исходному файлу: ")
                    destination_path = input(
                        "Путь для сохранения результата: "
                    )
                    # Вводим пароль без отображения в консоли
                    password = getpass("Введите пароль: ")
                    # Показываем ошибки передачи файла, связанные с параметрами или ответом сервера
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
                    # Возвращаемся к вводу команд после обработки файла
                    continue
                # Отправляем команду на сервер
                send_message(client, message)
                # Читаем ответ от сервера
                data = reader.readline()
                # Заканчиваем цикл, когда сервер закрыл соединение
                if not data:
                    print("Сервер закрыл соединение")
                    break
                # Декодируем и выводим ответ сервера
                response = data.decode("utf-8").rstrip("\r\n")
                print("Ответ сервера:", response)
                # Ответ на bye подтверждает завершение сеанса
                if response == "bye variant 2":
                    break
    # Показываем ошибки соединения и декодирования ответа
    except (OSError, UnicodeError) as error:
        print("Ошибка:", error)
    # Закрываем клиентский сокет при любом выходе из цикла
    finally:
        client.close()
        print("Соединение закрыто")

# Запускаем консольный клиент при прямом запуске файла
if __name__ == "__main__":
    start_client()
