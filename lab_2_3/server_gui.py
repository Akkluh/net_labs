# Используем socket для прослушивания входящих TCP-соединений
import socket
# Выносим приём подключений и работу с клиентами в отдельные потоки
import threading
# Передаём записи журнала из фоновых потоков в поток интерфейса
import queue
# Используем Tkinter для создания окна и обработки событий
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
# Переиспользуем обработчик подключений консольного сервера
from server import handle_client

# Графический интерфейс сервера
class ServerGUI:
    # Инициализация графического интерфейса сервера
    def __init__(self, root):
        # Сохраняем ссылку на корневое окно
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
        # Назначаем обработчик, который остановит сервер при закрытии окна
        self.root.protocol("WM_DELETE_WINDOW", self.close)
    # Создание виджетов интерфейса
    def create_widgets(self):
        # Создаем основной фрейм с отступами
        frame = ttk.Frame(self.root, padding=15)
        # Растягиваем основной фрейм на всё доступное место в окне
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
        # Связываем поля ввода с переменными сетевых настроек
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
        # Привязываем кнопку запуска к открытию сокета прослушивания
        self.start_button = ttk.Button(
            buttons,
            text="Запустить сервер",
            command=self.start
        )
        self.start_button.pack(side="left", padx=5)
        # Отключаем кнопку остановки до первого запуска сервера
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
        # Добавляем подпись над журналом событий
        ttk.Label(
            frame, text="Журнал событий:"
        ).pack(anchor="w")
        # Делаем журнал недоступным для редактирования пользователем
        self.log_area = ScrolledText(
            frame, height=15, state="disabled"
        )
        self.log_area.pack(fill="both", expand=True)
    
    # Метод для добавления сообщений в очередь
    def log(self, message):
        # Кладём сообщение в потокобезопасную очередь для последующего вывода
        self.messages.put(message)

    # Метод для обновления интерфейса
    def update_interface(self):
        # Получаем сообщения от рабочих потоков
        while True:
            try:
                # Читаем очередное сообщение без ожидания
                message = self.messages.get_nowait()
            # Выходим из цикла, когда в очереди больше нет сообщений
            except queue.Empty:
                break
            # Добавляем сообщение в журнал событий
            self.log_area.configure(state="normal")
            # Добавляем строку в конец журнала и прокручиваем к новой записи
            self.log_area.insert("end", message + "\n")
            self.log_area.see("end")
            # Возвращаем журнал в режим только для чтения
            self.log_area.configure(state="disabled")
        # Обновляем количество клиентов
        count = 0
        if self.session is not None:
            # Читаем количество клиентов под той же блокировкой, что и при изменении множества
            with self.session["lock"]:
                count = len(self.session["clients"])
        # Обновляем счётчик на экране и планируем следующую проверку
        self.client_count.set(f"Клиентов: {count}")
        self.root.after(100, self.update_interface)
    
    # Метод для запуска сервера
    def start(self):
        # Если сессия уже существует, повторный запуск не нужен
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
            # Таймаут позволяет периодически проверять запрос остановки в цикле accept
            listener.settimeout(0.5)
        # Закрываем сокет и показываем ошибку, если запуск прервался
        except (OSError, ValueError) as error:
            listener.close()
            messagebox.showerror("Ошибка запуска", str(error))
            return
        # Создаем сессию сервера, содержащую сокет, событие остановки, множество клиентов и блокировку
        session = {
            "socket": listener,
            # Используем событие для остановки и блокировку для доступа к сокетам клиентов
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
            # Если подключений пока нет, переходим к повторной проверке события остановки
            except socket.timeout:
                continue
            # При ошибке прослушивания завершаем приём и пишем в журнал, если сервер не останавливали
            except OSError as error:
                if not session["stop"].is_set():
                    self.log(f"Ошибка сервера: {error}")
                break
            # Отключаем таймаут на клиентском сокете для чтения команд
            client.settimeout(None)
            # Добавляем клиента в множество клиентов с блокировкой, проверяем событие остановки
            with session["lock"]:
                # Закрываем новое соединение, если остановка началась во время accept
                if session["stop"].is_set():
                    client.close()
                    break
                # Регистрируем клиентский сокет в текущей сессии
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
            # Убираем сокет из множества клиентов и при обычном выходе, и при ошибке
            with session["lock"]:
                session["clients"].discard(client)
    # Метод для остановки сервера
    def stop(self):
        # Получаем текущую сессию сервера
        session = self.session
        # Завершаем метод, если активной сессии нет
        if session is None:
            return
        # Сигнализируем об остановке и закрываем сокет прослушивания
        session["stop"].set()
        session["socket"].close()
        # Копируем список клиентов под блокировкой, чтобы обработать сокеты вне неё
        with session["lock"]:
            clients = list(session["clients"])
        for client in clients:
            try:
                # Прерываем чтение и запись в каждом клиентском соединении
                client.shutdown(socket.SHUT_RDWR)
            # Продолжаем остановку сервера, даже если shutdown вернул ошибку
            except OSError:
                pass
            # Закрываем клиентский сокет
            client.close()
        # Сбрасываем сессию, счётчик и кнопки в состояние остановленного сервера
        self.session = None
        self.status.set("Сервер остановлен")
        self.client_count.set("Клиентов: 0")
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        # Записываем остановку в журнал событий
        self.log("Сервер остановлен")

    # Метод для закрытия окна и остановки сервера
    def close(self):
        # Останавливаем сервер перед уничтожением окна
        self.stop()
        self.root.destroy()
        
# Запуск графического интерфейса сервера
if __name__ == "__main__":
    # Создаём корневое окно и экземпляр интерфейса сервера
    root = tk.Tk()
    app = ServerGUI(root)
    # Запускаем цикл обработки событий Tkinter
    root.mainloop()