# Константы для работы с Telnet
# Начало служебной команды
IAC = 255 
# Клиент предлагает включить опцию
WILL = 251
# Клиент отказывается от опции
WONT = 252
# Клиент просит сервер включить опцию
DO = 253
# Клиент просит не использовать опцию
DONT = 254
# Начало дополнительного согласования
SB = 250
# Конец дополнительного согласования
SE = 240

MAX_LINE = 1024 * 1024


class ProtocolReader:
    def __init__(self, sock):
        self.sock = sock
        self.stream = self.read_data_bytes()
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_value, traceback):
        self.stream.close()
    def read_data_bytes(self):
        state = "normal"
        command = None
        while True:
            chunk = self.sock.recv(4096)
            if not chunk:
                if state != "normal":
                    raise OSError(
                        "Неполная команда Telnet"
                    )
                return
            for byte in chunk:
                if state == "normal":
                    if byte == IAC:
                        state = "iac"
                    else:
                        yield byte
                elif state == "iac":
                    if byte == IAC:
                        yield IAC
                        state = "normal"
                    elif byte in (WILL, WONT, DO, DONT):
                        command = byte
                        state = "option"
                    elif byte == SB:
                        state = "subnegotiation"
                    else:
                        state = "normal"
                elif state == "option":
                    if command == WILL:
                        self.sock.sendall(
                            bytes([IAC, DONT, byte])
                        )
                    elif command == DO:
                        self.sock.sendall(
                            bytes([IAC, WONT, byte])
                        )
                    state = "normal"
                elif state == "subnegotiation":
                    if byte == IAC:
                        state = "subnegotiation_iac"
                elif state == "subnegotiation_iac":
                    if byte == SE:
                        state = "normal"
                    else:
                        state = "subnegotiation"

    def readline(self, limit=MAX_LINE):
        line = bytearray()
        for byte in self.stream:
            # CR NUL — альтернативный конец строки
            if byte == 0 and line.endswith(b"\r"):
                line.pop()
                byte = 10
            # Разделитель из методички
            if byte == 0x10:
                byte = 10
            line.append(byte)
            if len(line) > limit:
                raise OSError("Слишком длинная строка")
            # LF — конец команды
            if byte == 10:
                return bytes(line)
        if line:
            raise OSError("Получена неполная команда")
        return b""
