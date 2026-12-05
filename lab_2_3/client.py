import socket

# Настройки сервера
HOST = "127.0.0.1"
PORT = 5000

# Функция для отправки сообщения на сервер
def send_message(client, message):
    client.sendall((message + "\n").encode("utf-8"))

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
