# Кодируем дешифрованный текст в JSON для передачи одной строкой
import json
# Подключаем функции шифрования и дешифрования текста
from crypto_utils import encrypt_text, decrypt_text
# Принимаем подключения и обмениваемся данными по TCP
import socket
# Обслуживаем каждого клиента в отдельном потоке
import threading
# Используем временные файлы для входных и обработанных данных
import tempfile
# Подключаем обработку файлов и минимальный размер зашифрованного файла
from file_crypto import encrypt_file, decrypt_file, OVERHEAD
# Читаем и отправляем файлы по общему протоколу
from file_io import send_file, receive_file
# Декодируем текст, переданный клиентом с маркером @text
import base64
from protocol import ProtocolReader

# Адрес и порт консольного сервера по умолчанию
HOST = "127.0.0.1"
PORT = 5000

# Функция для отправки сообщения клиенту
def send_message(client, message):
    # Добавляем перевод строки и кодируем ответ в UTF-8 перед отправкой
    client.sendall((message + "\r\n").encode("utf-8"))

# Функция для обработки команд шифрования и дешифрования
def process_crypto_command(command, argument):
    # Проверяем, что аргумент содержит запятую для разделения сообщения и пароля
    if "," not in argument:
        # Сообщаем клиенту, что разделитель между текстом и паролем отсутствует
        return "error invalid command format"
    # Разделяем аргумент на сообщение и пароль, используя rsplit для разделения с конца строки
    message, password = argument.rsplit(",", 1)
    # Удаляем пробелы вокруг пароля и проверяем, что он не пустой
    password = password.strip()
    if not password:
        # Возвращаем отдельную ошибку для пароля, пустого после удаления пробелов
        return "error empty password"
    try:
        # Обрабатываем команды шифрования и дешифрования
        if command == "encrypt":

            # Клиент может прислать исходный текст в Base64, чтобы передать его в одной строке
            if message.startswith("@text:"):
                message = base64.b64decode(
                    message[6:],
                    # Включаем строгую проверку формата Base64 перед декодированием UTF-8
                    validate=True
                ).decode("utf-8")

            # Шифруем восстановленный или переданный напрямую текст
            result = encrypt_text(message, password)

            # Префикс ok отделяет успешный ответ от сообщения об ошибке
            return "ok " + result
        elif command == "decrypt":
            # Дешифруем полученную строку Base64 и проверяем целостность данных
            result = decrypt_text(message, password)
            # Упаковываем строку в JSON, чтобы её переводы строк не разбивали ответ
            return "ok " + json.dumps(
                result,
                # Оставляем буквы Unicode читаемыми, экранируя управляющие символы средствами JSON
                ensure_ascii=False
            )
    # Возвращаем общую ошибку при неверном пароле или некорректных данных
    except ValueError:
        return "error invalid data or password"
    # Возвращаем ошибку для команды, которую эта функция не обрабатывает
    return "error unknown command"

# Функция для приёма, обработки и обратной отправки файла
def process_file_command(client, reader, command, argument, log=print):
    # Убираем префикс @file вместе с пробелом
    params = argument[6:]
    # Проверяем формат команды
    if "," not in params:
        send_message(client, "error invalid command format")
        return
    # Отделяем размер файла от пароля и убираем пробелы вокруг пароля
    size_text, password = params.rsplit(",", 1)
    password = password.strip()
    # Отклоняем пустой пароль до приёма файла
    if not password:
        send_message(client, "error empty password")
        return
    # Получаем размер входного файла
    try:
        size = int(size_text.strip())
        # Размер файла может быть нулевым, но не отрицательным
        if size < 0:
            raise ValueError()
    except ValueError:
        send_message(client, "error invalid file size")
        return
    # При дешифровании проверяем, помещаются ли заголовок и тег HMAC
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
            # Для шифрования читаем исходный файл и пишем результат во второй временный файл
            if command == "encrypt":
                encrypt_file(
                    source, destination, size, password
                )
            # Для дешифрования проверяем целостность перед записью исходных данных
            elif command == "decrypt":
                decrypt_file(
                    source, destination, size, password
                )
        # При ошибке данных отправляем только строку с ошибкой
        except ValueError:
            send_message(
                client,
                "error invalid data or password"
            )
            return
        # Получаем размер результата
        result_size = destination.tell()
        # Перематываем результат к началу перед отправкой
        destination.seek(0)
        # Сообщаем размер результата клиенту
        send_message(
            client,
            f"ok file {result_size}"
        )
        # Отправляем обработанный файл
        send_file(client, destination, result_size)
        # Записываем в журнал размер входного и выходного файла
        log(f"Файл обработан: {size} -> {result_size} байтов")

# Функция для обработки подключений клиентов
def handle_client(client, address, log=print):
    # Отмечаем подключение в журнале и ожидаем регистрации клиента
    log(f"Клиент подключился: {address}")
    registered = False
    try:
        # Читаем строку из сокета
        with ProtocolReader(client) as reader:
            # Читаем команды, пока клиент не завершит сеанс или не закроет соединение
            while True:
                # Читаем строку от клиента
                data = reader.readline()
                # Пустое чтение означает закрытие соединения клиентом
                if not data:
                    break
                # Декодируем строку в UTF-8 и удаляем символы новой строки
                message = data.decode("utf-8").rstrip("\r\n")
                # Разделяем сообщение на команду и аргумент
                parts = message.split(maxsplit=1)
                # Пропускаем строку, в которой нет команды
                if not parts:
                    continue
                # Приводим имя команды к нижнему регистру и оставляем аргумент как есть
                command = parts[0].lower()
                argument = parts[1] if len(parts) > 1 else ""
                # Записываем в журнал имя команды без аргумента
                log(f"{address}: команда {command}")
                # Обрабатываем команды в зависимости от их типа
                if command == "hello":
                    # Регистрируем клиента, если он указал номер варианта 2
                    if argument == "2":
                        registered = True
                        response = "hello variant 2"
                    else:
                        response = "error incorrect variant"
                # Разрешаем выполнять остальные команды только после регистрации
                elif not registered:
                    response = "error registration required"
                # Проверяем вариант перед завершением зарегистрированного сеанса
                elif command == "bye":
                    if argument == "2":
                        # Отправляем подтверждение выхода отдельно, перед остановкой цикла
                        send_message(client, "bye variant 2")
                        break
                    else:
                        response = "error incorrect variant"
                elif command == "echo":
                    # Возвращаем аргумент эхо-команды без преобразования
                    response = argument
                elif command == "upper":
                    # Преобразуем аргумент команды upper в верхний регистр
                    response = argument.upper()
                elif command in ("encrypt", "decrypt"):
                    # Маркер @file означает, что после команды последует отдельная передача файла
                    if argument.startswith("@file "):
                        process_file_command(
                            client,
                            reader,
                            command,
                            argument,
                            log
                        )
                        # Обработчик файла уже сам отправил все ответы на команду
                        continue
                    else:
                        # Передаём текстовую команду в обработчик шифрования и дешифрования
                        response = process_crypto_command(
                            command,
                            argument
                        )
                else:
                    response = "error unknown command"
                # Отправляем текстовый ответ с переводом строки
                send_message(client, response)
    # Записываем в журнал ошибки соединения и декодирования входных данных
    except (OSError, UnicodeError) as error:
        log(f"Ошибка клиента {address}: {error}")
    # Закрываем клиентский сокет и отмечаем отключение в журнале
    finally:
        client.close()
        log(f"Клиент отключился: {address}")

# Функция для запуска сервера
def start_server():
    # Создаем сокет для сервера
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Привязываем сокет к адресу и включаем прослушивание с очередью до пяти подключений
    server.bind((HOST, PORT))
    server.listen(5)

    # Сообщаем адрес запуска и переходим к ожиданию клиентов
    print(f"Сервер запущен на {HOST}:{PORT}")
    print("Ожидание подключений...")
    try:
        # Основной цикл для принятия подключений от клиентов
        while True:
            # Принимаем следующее подключение и передаём его в отдельный поток
            client, address = server.accept()
            thread = threading.Thread(
                target=handle_client,
                args=(client, address),
                # Поток-демон завершится вместе с основным процессом
                daemon=True
            )
            thread.start()
    # Обрабатываем остановку консольного сервера через Ctrl+C
    except KeyboardInterrupt:
        print("\nСервер остановлен")
    # Освобождаем сокет прослушивания при выходе
    finally:
        server.close()
# Запускаем консольный сервер при прямом запуске файла
if __name__ == "__main__":
    start_server()
