import socket
import threading
import queue
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from server import handle_client

class ServerGUI:
    # Инициализация графического интерфейса сервера
    def __init__(self, root):
        self.root = root
        # Устанавливаем заголовок окна и размеры
        root.title("Server")
        root.geometry("720x500")
        # Инициализируем переменные для хранения состояния сервера и сообщений
        self.session = None
        self.messages = queue.Queue()
        # Инициализируем переменные для хранения IP-адреса, порта, статуса и количества клиентов
        self.host = tk.StringVar(value="127.0.0.1")
        self.port = tk.StringVar(value="5000")
        self.status = tk.StringVar(value="Сервер остановлен")
        self.client_count = tk.StringVar(value="Клиентов: 0")
        # Создаем виджеты интерфейса
        self.create_widgets()
        # Запускаем периодическое обновление интерфейса
        self.root.after(100, self.update_interface)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
    # Создание виджетов интерфейса
    def create_widgets(self):
        # Создаем основной фрейм с отступами
        frame = ttk.Frame(self.root, padding=15)
        frame.pack(fill="both", expand=True)
        # Создаем заголовок окна
        ttk.Label(
            frame,
            text="Сервер шифрования ChaCha20",
            font=("Arial", 18, "bold")
        ).pack(pady=(0, 15))
        # Создаем фрейм для настроек сервера
        settings = ttk.LabelFrame(
            frame, text="Настройки сервера", padding=10
        )
        settings.pack(fill="x")
        # Создаем виджеты для ввода IP-адреса и порта
        ttk.Label(settings, text="IP-адрес:").grid(
            row=0, column=0, padx=5
        )
        ttk.Entry(
            settings, textvariable=self.host, width=20
        ).grid(row=0, column=1, padx=5)
        ttk.Label(settings, text="Порт:").grid(
            row=0, column=2, padx=5
        )
        ttk.Entry(
            settings, textvariable=self.port, width=10
        ).grid(row=0, column=3, padx=5)
        # Создаем фрейм для кнопок управления сервером
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=12)
        self.start_button = ttk.Button(
            buttons,
            text="Запустить сервер",
            command=self.start
        )
        self.start_button.pack(side="left", padx=5)
        self.stop_button = ttk.Button(
            buttons,
            text="Остановить сервер",
            command=self.stop,
            state="disabled"
        )
        self.stop_button.pack(side="left", padx=5)
        # Создаем виджеты для отображения статуса сервера и количества клиентов
        ttk.Label(
            frame, textvariable=self.status
        ).pack(anchor="w")
        ttk.Label(
            frame, textvariable=self.client_count
        ).pack(anchor="w", pady=5)
        ttk.Label(
            frame, text="Журнал событий:"
        ).pack(anchor="w")
        self.log_area = ScrolledText(
            frame, height=15, state="disabled"
        )
        self.log_area.pack(fill="both", expand=True)
    
    # Метод для добавления сообщений в очередь
    def log(self, message):
        self.messages.put(message)

    # Метод для обновления интерфейса
    def update_interface(self):
        # Получаем сообщения от рабочих потоков
        while True:
            try:
                message = self.messages.get_nowait()
            except queue.Empty:
                break
            # Добавляем сообщение в журнал событий
            self.log_area.configure(state="normal")
            self.log_area.insert("end", message + "\n")
            self.log_area.see("end")
            self.log_area.configure(state="disabled")
        # Обновляем количество клиентов
        count = 0
        if self.session is not None:
            with self.session["lock"]:
                count = len(self.session["clients"])
        self.client_count.set(f"Клиентов: {count}")
        self.root.after(100, self.update_interface)
    
    # Метод для запуска сервера
    def start(self):
        if self.session is not None:
            return
        # Создаем сокет для прослушивания входящих соединений
        listener = socket.socket(
            socket.AF_INET, socket.SOCK_STREAM
        )
        try:
            # Получаем IP-адрес и порт из виджетов интерфейса
            host = self.host.get().strip()
            port = int(self.port.get())
            # Проверяем корректность порта
            if not 1 <= port <= 65535:
                raise ValueError("Некорректный порт")
            # Привязываем сокет к указанному IP-адресу и порту, начинаем прослушивание
            listener.bind((host, port))
            listener.listen(5)
            listener.settimeout(0.5)
        except (OSError, ValueError) as error:
            listener.close()
            messagebox.showerror("Ошибка запуска", str(error))
            return
        # Создаем сессию сервера, содержащую сокет, событие остановки, множество клиентов и блокировку
        session = {
            "socket": listener,
            "stop": threading.Event(),
            "clients": set(),
            "lock": threading.Lock()
        }
        # Сохраняем сессию сервера в атрибуте класса
        self.session = session
        # Создаем и запускаем поток для обработки входящих соединений
        thread = threading.Thread(
            target=self.accept_clients,
            args=(session,),
            daemon=True
        )
        thread.start()
        # Обновляем статус сервера и состояние кнопок управления
        self.status.set(f"Сервер запущен: {host}:{port}")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        # Добавляем сообщение о запуске сервера в журнал событий
        self.log(f"Сервер запущен на {host}:{port}")

    # Метод для обработки входящих соединений
    def accept_clients(self, session):
        # Получаем сокет прослушивания из сессии
        listener = session["socket"]
        # Запускаем цикл обработки входящих соединений до тех пор, пока не будет установлено событие остановки
        while not session["stop"].is_set():
            try:
                # Принимаем входящее соединение
                client, address = listener.accept()
            except socket.timeout:
                continue
            except OSError as error:
                if not session["stop"].is_set():
                    self.log(f"Ошибка сервера: {error}")
                break
            # Устанавливаем таймаут для клиента в None, чтобы отключить таймаут
            client.settimeout(None)
            # Добавляем клиента в множество клиентов с блокировкой, проверяем событие остановки
            with session["lock"]:
                if session["stop"].is_set():
                    client.close()
                    break
                session["clients"].add(client)
            # Создаем и запускаем поток для обработки клиента
            thread = threading.Thread(
                target=self.client_worker,
                args=(session, client, address),
                daemon=True
            )
            thread.start()

    # Метод для обработки клиента
    def client_worker(self, session, client, address):
        try:
            # Вызываем функцию handle_client для обработки клиента
            handle_client(client, address, self.log)
        finally:
            with session["lock"]:
                session["clients"].discard(client)
    # Метод для остановки сервера
    def stop(self):
        # Получаем текущую сессию сервера
        session = self.session
        if session is None:
            return
        session["stop"].set()
        session["socket"].close()
        with session["lock"]:
            clients = list(session["clients"])
        for client in clients:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            client.close()
        self.session = None
        self.status.set("Сервер остановлен")
        self.client_count.set("Клиентов: 0")
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.log("Сервер остановлен")

    # Метод для закрытия окна и остановки сервера
    def close(self):
        self.stop()
        self.root.destroy()
        
# Запуск графического интерфейса сервера
if __name__ == "__main__":
    root = tk.Tk()
    app = ServerGUI(root)
    root.mainloop()