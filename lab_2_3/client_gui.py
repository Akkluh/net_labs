import socket
import threading
import queue
import base64
import json
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
from client import send_message, read_response, transfer_file

# Графический интерфейс клиента
class ClientGUI:
    # Инициализация графического интерфейса клиента
    def __init__(self, root):
        # Сохраняем ссылку на корневое окно
        self.root = root
        # Устанавливаем заголовок окна и размеры
        root.title("Client")
        root.geometry("760x650")
        # Инициализируем переменные для хранения состояния соединения, сокета и потоков
        self.sock = None
        self.reader = None
        # Инициализируем переменные для хранения состояния занятости, закрытия и очереди событий
        self.busy = False
        self.closing = False
        self.events = queue.Queue()
        # Инициализируем переменные для хранения IP-адреса, порта, пароля, статуса соединения и состояния
        self.host = tk.StringVar(value="127.0.0.1")
        self.port = tk.StringVar(value="5000")
        self.password = tk.StringVar()
        self.connection_status = tk.StringVar(
            value="Не подключено"
        )
        self.status = tk.StringVar(value="Готов к работе")
        # Инициализируем список кнопок для операций шифрования и дешифрования
        self.operation_buttons = []
        self.create_widgets()
        self.update_buttons()
        root.after(100, self.process_events)
        root.protocol("WM_DELETE_WINDOW", self.close)

    # Создание виджетов интерфейса
    def create_widgets(self):
        # Создаем основной фрейм с отступами
        frame = ttk.Frame(self.root, padding=15)
        frame.pack(fill="both", expand=True)
        # Создаем заголовок окна
        ttk.Label(
            frame,
            text="Клиент шифрования ChaCha20",
            font=("Arial", 18, "bold")
        ).pack(pady=(0, 12))
        # Создаем фрейм для настроек подключения
        settings = ttk.LabelFrame(
            frame, text="Подключение", padding=10
        )
        settings.pack(fill="x")
        # Создаем виджеты для ввода IP-адреса и порта
        ttk.Label(settings, text="IP-адрес:").grid(
            row=0, column=0, padx=5
        )
        ttk.Entry(
            settings, textvariable=self.host, width=18
        ).grid(row=0, column=1, padx=5)
        ttk.Label(settings, text="Порт:").grid(
            row=0, column=2, padx=5
        )
        ttk.Entry(
            settings, textvariable=self.port, width=8
        ).grid(row=0, column=3, padx=5)
        # Создаем кнопки для подключения и отключения
        self.connect_button = ttk.Button(
            settings,
            text="Подключиться",
            command=self.connect
        )
        self.connect_button.grid(row=1, column=0,
                                 columnspan=2, pady=8)
        self.disconnect_button = ttk.Button(
            settings,
            text="Отключиться",
            command=self.disconnect
        )
        self.disconnect_button.grid(row=1, column=2,
                                    columnspan=2, pady=8)
        # Создаем виджеты для отображения статуса соединения и состояния
        ttk.Label(
            frame, textvariable=self.connection_status
        ).pack(anchor="w", pady=5)
        # Создаем фрейм для ввода пароля
        password_frame = ttk.Frame(frame)
        password_frame.pack(fill="x", pady=5)
        ttk.Label(
            password_frame, text="Пароль:"
        ).pack(side="left")
        ttk.Entry(
            password_frame,
            textvariable=self.password,
            show="*"
        ).pack(side="left", fill="x", expand=True, padx=10)
        # Создаем вкладки для работы с текстом и файлами
        notebook = ttk.Notebook(frame)
        notebook.pack(fill="both", expand=True, pady=10)
        text_tab = ttk.Frame(notebook, padding=10)
        file_tab = ttk.Frame(notebook, padding=10)
        notebook.add(text_tab, text="Текст")
        notebook.add(file_tab, text="Файлы")
        self.create_text_tab(text_tab)
        self.create_file_tab(file_tab)
    # Создание вкладки для работы с текстом
    def create_text_tab(self, parent):
        # Создаем заголовок вкладки
        ttk.Label(
            parent, text="Исходное сообщение:"
        ).pack(anchor="w")
        # Создаем виджет для ввода текста
        self.input_text = ScrolledText(parent, height=6)
        self.input_text.pack(fill="both", expand=True)
        # Создаем фрейм для кнопок шифрования и дешифрования
        buttons = ttk.Frame(parent)
        buttons.pack(pady=10)
        # Создаем кнопки для шифрования и дешифрования текста
        encrypt_button = ttk.Button(
            buttons,
            text="Зашифровать",
            command=lambda: self.text_action("encrypt")
        )
        encrypt_button.pack(side="left", padx=5)
        decrypt_button = ttk.Button(
            buttons,
            text="Дешифровать",
            command=lambda: self.text_action("decrypt")
        )
        decrypt_button.pack(side="left", padx=5)
        self.operation_buttons.extend([
            encrypt_button, decrypt_button
        ])
        # Создаем виджет для отображения результата операции
        ttk.Label(
            parent, text="Результат:"
        ).pack(anchor="w")
        # Создаем виджет для отображения результата операции
        self.output_text = ScrolledText(parent, height=6)
        self.output_text.pack(fill="both", expand=True)
        # Создаем кнопку для использования результата в качестве исходного текста
        ttk.Button(
            parent,
            text="Использовать результат",
            command=self.use_result
        ).pack(pady=8)

    # Создание вкладки для работы с файлами
    def create_file_tab(self, parent):
        # Создаем заголовок вкладки
        ttk.Label(
            parent,
            text="Шифрование и дешифрование файлов",
            font=("Arial", 14, "bold")
        ).pack(pady=15)
        # Создаем инструкцию для выбора файла и места сохранения результата
        ttk.Label(
            parent,
            text="Выберите файл и место сохранения результата."
        ).pack(pady=10)
        # Создаем кнопки для шифрования и дешифрования файлов
        encrypt_button = ttk.Button(
            parent,
            text="Зашифровать файл",
            command=lambda: self.file_action("encrypt")
        )
        encrypt_button.pack(fill="x", pady=8)
        decrypt_button = ttk.Button(
            parent,
            text="Дешифровать файл",
            command=lambda: self.file_action("decrypt")
        )
        decrypt_button.pack(fill="x", pady=8)
        self.operation_buttons.extend([
            encrypt_button, decrypt_button
        ])

    # Обновление состояния кнопок в зависимости от состояния соединения и занятости
    def update_buttons(self):
        connected = self.sock is not None
        self.connect_button.configure(
            state="normal"
            if not connected and not self.busy
            else "disabled"
        )
        self.disconnect_button.configure(
            state="normal"
            if connected and not self.busy
            else "disabled"
        )
        for button in self.operation_buttons:
            button.configure(
                state="normal"
                if connected and not self.busy
                else "disabled"
            )
        self.connection_status.set(
            "Подключено — вариант 2"
            if connected else "Не подключено"
        )

    # Запуск фоновой задачи с обработкой событий и обновлением интерфейса
    def run_task(self, action, description, on_success=None):
        # Если уже выполняется другая задача, выходим
        if self.busy:
            return
        # Устанавливаем состояние занятости, обновляем статус и кнопки
        self.busy = True
        self.status.set(description)
        self.update_buttons()
        # Определяем функцию-воркер для выполнения задачи в отдельном потоке
        def worker():
            try:
                # Выполняем действие и помещаем результат в очередь событий
                result = action()
                # Если есть функция обратного вызова, передаем результат в нее
                self.events.put((
                    True, result, on_success
                ))
            except ValueError as error:
                # Ошибка пароля или параметров
                self.events.put((
                    False, str(error), None
                ))
            except Exception as error:
                # При сетевой ошибке соединение больше нельзя считать корректным
                self.close_connection()
                self.events.put((
                    False, str(error), None
                ))
        # Запускаем воркер в отдельном потоке
        threading.Thread(
            target=worker,
            daemon=True
        ).start()

    def process_events(self):
        while True:
            try:
                success, result, callback = (
                    self.events.get_nowait()
                )
            except queue.Empty:
                break
            self.busy = False
            self.update_buttons()
            if self.closing:
                self.close_connection()
                self.root.destroy()
                return
            if success:
                self.status.set("Операция завершена")
                if callback is not None:
                    callback(result)
            else:
                self.status.set("Ошибка операции")
                messagebox.showerror("Ошибка", result)

        self.root.after(100, self.process_events)

    def connect(self):
        try:
            host = self.host.get().strip()
            port = int(self.port.get())
            if not host or not 1 <= port <= 65535:
                raise ValueError("Некорректный адрес или порт")
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        def action():
            try:
                self.sock = socket.create_connection(
                    (host, port), timeout=10
                )
                self.reader = self.sock.makefile("rb")
                send_message(self.sock, "hello 2")
                response = read_response(self.reader)
                if response != "hello variant 2":
                    raise OSError(
                        f"Ошибка регистрации: {response}"
                    )
                self.sock.settimeout(None)
            except Exception:
                self.close_connection()
                raise
        self.run_task(action, "Подключение к серверу...")

    def disconnect(self):
        def action():
            try:
                send_message(self.sock, "bye 2")
                response = read_response(self.reader)
                if response != "bye variant 2":
                    raise OSError(
                        f"Неожиданный ответ: {response}"
                    )
            finally:
                self.close_connection()
        self.run_task(action, "Отключение...")

    def close_connection(self):
        if self.reader is not None:
            try:
                self.reader.close()
            except OSError:
                pass
            self.reader = None
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def get_password(self):
        password = self.password.get()
        if (
            not password
            or password != password.strip()
            or "," in password
            or "\r" in password
            or "\n" in password
        ):
            raise ValueError(
                "Введите пароль без запятых "
                "и пробелов по краям"
            )
        return password

    def text_action(self, command):
        try:
            password = self.get_password()
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        message = self.input_text.get("1.0", "end-1c")
        if command == "encrypt":
            encoded = base64.b64encode(
                message.encode("utf-8")
            ).decode("ascii")
            argument = "@text:" + encoded
        else:
            argument = message.strip()
        def action():
            request = f"{command} {argument}, {password}"
            send_message(self.sock, request)
            response = read_response(self.reader)
            if response.startswith("error "):
                raise ValueError(response)
            if not response.startswith("ok "):
                raise OSError("Некорректный ответ сервера")
            result = response[3:]
            if command == "decrypt":
                try:
                    result = json.loads(result)
                except ValueError as error:
                    raise OSError(
                        "Некорректный результат дешифрования"
                    ) from error
                if not isinstance(result, str):
                    raise OSError("Ожидалась строка")
            return result
        self.run_task(
            action,
            "Обработка текста...",
            self.show_result
        )

    def show_result(self, result):
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", result)

    def use_result(self):
        result = self.output_text.get("1.0", "end-1c")
        self.input_text.delete("1.0", "end")
        self.input_text.insert("1.0", result)

    def file_action(self, command):
        try:
            password = self.get_password()
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        source = filedialog.askopenfilename(
            title="Выберите исходный файл"
        )
        if not source:
            return
        name = Path(source).name
        if command == "encrypt":
            default_name = name + ".enc"
        else:
            default_name = (
                name.removesuffix(".enc")
                if name.endswith(".enc")
                else "restored_" + name
            )
        destination = filedialog.asksaveasfilename(
            title="Сохранить результат",
            initialfile=default_name
        )
        if not destination:
            return
        def action():
            transfer_file(
                self.sock,
                self.reader,
                command,
                source,
                destination,
                password
            )
            return destination
        def success(path):
            messagebox.showinfo(
                "Готово",
                f"Файл сохранён:\n{path}"
            )
        self.run_task(
            action,
            "Передача и обработка файла...",
            success
        )

    def close(self):
        if self.busy:
            cancel = messagebox.askyesno(
                "Выход",
                "Прервать текущую операцию и выйти?"
            )
            if not cancel:
                return
            self.closing = True
            if self.sock is not None:
                try:
                    self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            # Окно закроется после завершения рабочего потока и очистки ресурсов
            return
        self.close_connection()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ClientGUI(root)
    root.mainloop()
