import socket

HOST = "127.0.0.1"
PORT = 5000

def send_message(client, message):
    client.sendall((message + "\n").encode("utf-8"))

def start_client():
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client.connect((HOST, PORT))
        print(f"Подключение к {HOST}:{PORT} успешно!")
        with client.makefile("rb") as reader:
            while True:
                message = input("Введите команду: ")
                if not message.strip():
                    continue
                send_message(client, message)
                data = reader.readline()
                if not data:
                    print("Сервер закрыл соединение")
                    break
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
