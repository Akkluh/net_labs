
import socket
import json

HOST = "127.0.0.1"
PORT = 5000

with socket.create_connection(
    (HOST, PORT), timeout=10
) as client:

    with client.makefile("rb") as reader:

        def request(command):
            client.sendall(command)

            response = reader.readline()

            return response.decode("utf-8").rstrip("\r\n")

        # Тест обычного LF
        response = request(b"hello 2\n")
        assert response == "hello variant 2"
        print("LF: OK")

        # Тест CRLF
        response = request(b"HELLO 2\r\n")
        assert response == "hello variant 2"
        print("CRLF: OK")

        # Тест разделителя из методички
        response = request(b"hello 2\x10")
        assert response == "hello variant 2"
        print("0x10: OK")

        # Тест CR NUL
        response = request(b"hello 2\r\x00")
        assert response == "hello variant 2"
        print("CR NUL: OK")

        # Тест согласования параметров Telnet
        client.sendall(bytes([255, 251, 1]))

        response = reader.read(3)

        assert response == bytes([255, 254, 1])
        print("Telnet negotiation: OK")

        # Тест команды, отправленной частями
        client.sendall(b"hel")
        client.sendall(b"lo ")
        client.sendall(b"2\n")

        response = reader.readline().decode(
            "utf-8"
        ).rstrip("\r\n")

        assert response == "hello variant 2"
        print("Fragmented command: OK")

        # Две команды за один вызов sendall
        client.sendall(b"echo first\nupper second\n")

        assert reader.readline().strip() == b"first"
        assert reader.readline().strip() == b"SECOND"

        print("Multiple commands: OK")

        # Шифрование
        response = request(
            b"encrypt Hello, test123\n"
        )

        assert response.startswith("ok ")

        encrypted = response[3:]

        print("Encryption: OK")

        # Дешифрование
        response = request(
            f"decrypt {encrypted}, test123\n".encode()
        )

        assert response.startswith("ok ")
        assert json.loads(response[3:]) == "Hello"

        print("Decryption: OK")

        # Неправильный пароль
        response = request(
            f"decrypt {encrypted}, wrong\n".encode()
        )

        assert response.startswith("error ")

        print("Wrong password: OK")

        # Отключение клиента
        response = request(b"bye 2\n")

        assert response == "bye variant 2"
        assert reader.readline() == b""

        print("Disconnect: OK")

print("\nВсе тесты пройдены!")
