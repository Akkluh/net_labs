
import socket
import threading

HOST = "127.0.0.1"
PORT = 5000


def send_message(client, message):
    client.sendall((message + "\n").encode("utf-8"))


def handle_client(client, address):
    print(f"Клиент подключился: {address}")
    registered = False
    try:
        with client.makefile("rb") as reader:
            while True:
                data = reader.readline()
                if not data:
                    break
                message = data.decode("utf-8").rstrip("\r\n")
                print(f"{address}: {message}")
                parts = message.split(maxsplit=1)
                if not parts:
                    continue
                command = parts[0].lower()
                argument = parts[1] if len(parts) > 1 else ""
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
                else:
                    response = "error unknown command"
                send_message(client, response)
    except (OSError, UnicodeError) as error:
        print(f"Ошибка клиента {address}: {error}")
    finally:
        client.close()
        print(f"Клиент отключился: {address}")

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    server.bind((HOST, PORT))
    server.listen(5)

    print(f"Сервер запущен на {HOST}:{PORT}")
    print("Ожидание подключений...")
    try:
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
