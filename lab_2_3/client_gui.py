# Подключаем socket для создания TCP-соединения с сервером
import socket
# Выполняем сетевые операции в фоновых потоках
import threading
# Передаём результаты фоновых задач в главный поток через очередь
import queue
# Кодируем исходный текст в Base64 перед отправкой на сервер
import base64
# Разбираем дешифрованный текст, который сервер возвращает в JSON
import json
# Используем Tkinter для построения интерфейса и обработки событий окна
import tkinter as tk
# Используем Path, чтобы получить имя выбранного файла из полного пути
from pathlib import Path
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
# Переиспользуем сетевые функции консольного клиента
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
        # Готовим ссылки на сокет TCP и объект чтения ответов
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
        # Создаём виджеты и выставляем начальное состояние кнопок
        self.create_widgets()
        self.update_buttons()
        # Проверяем очередь результатов каждые 100 мс в потоке интерфейса
        root.after(100, self.process_events)
        # Назначаем свой обработчик закрытия окна
        root.protocol("WM_DELETE_WINDOW", self.close)

    # Создание виджетов интерфейса
    def create_widgets(self):
        # Создаем основной фрейм с отступами
        frame = ttk.Frame(self.root, padding=15)
        # Растягиваем основной фрейм по ширине и высоте окна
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
        # Связываем поле адреса с переменной self.host
        ttk.Entry(
            settings, textvariable=self.host, width=18
        ).grid(row=0, column=1, padx=5)
        ttk.Label(settings, text="Порт:").grid(
            row=0, column=2, padx=5
        )
        # Связываем поле порта с переменной self.port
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
        # Размещаем кнопку отключения рядом с кнопкой подключения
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
        # Маскируем ввод пароля звёздочками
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
        # Заполняем вкладки элементами для работы с текстом и файлами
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
        # Для той же функции обработки выбираем команду decrypt
        decrypt_button = ttk.Button(
            buttons,
            text="Дешифровать",
            command=lambda: self.text_action("decrypt")
        )
        decrypt_button.pack(side="left", padx=5)
        # Добавляем кнопки в общий список, чтобы включать или блокировать их вместе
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
        # Направляем нажатие кнопки дешифрования в файловый обработчик
        decrypt_button = ttk.Button(
            parent,
            text="Дешифровать файл",
            command=lambda: self.file_action("decrypt")
        )
        decrypt_button.pack(fill="x", pady=8)
        # Добавляем файловые кнопки в список операций, доступность которых зависит от соединения
        self.operation_buttons.extend([
            encrypt_button, decrypt_button
        ])

    # Обновление состояния кнопок в зависимости от состояния соединения и занятости
    def update_buttons(self):
        # Определяем наличие соединения по объекту сокета
        connected = self.sock is not None
        # Разрешаем подключение, если сокет ещё не создан и фоновой задачи нет
        self.connect_button.configure(
            state="normal"
            if not connected and not self.busy
            else "disabled"
        )
        # Разрешаем отключение только при активном соединении и отсутствии задачи
        self.disconnect_button.configure(
            state="normal"
            if connected and not self.busy
            else "disabled"
        )
        # Разрешаем шифрование и дешифрование при наличии соединения и отсутствии фоновой задачи
        for button in self.operation_buttons:
            button.configure(
                state="normal"
                if connected and not self.busy
                else "disabled"
            )
        # Обновляем подпись о состоянии соединения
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
                # Сохраняем обработчик вместе с результатом, чтобы вызвать его в потоке интерфейса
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

    # Обработка результатов фоновых задач в потоке интерфейса
    def process_events(self):
        # Обрабатываем все накопившиеся результаты
        while True:
            try:
                # Забираем событие без ожидания, чтобы интерфейс оставался отзывчивым
                success, result, callback = (
                    self.events.get_nowait()
                )
            # Прекращаем чтение, когда очередь пуста
            except queue.Empty:
                break
            # Освобождаем интерфейс после завершения задачи и пересчитываем состояние кнопок
            self.busy = False
            self.update_buttons()
            # Если пользователь подтвердил выход, закрываем соединение и уничтожаем окно
            if self.closing:
                self.close_connection()
                self.root.destroy()
                return
            # Показываем результат операции и вызываем обработчик успеха, если он задан
            if success:
                self.status.set("Операция завершена")
                if callback is not None:
                    callback(result)
            # При ошибке обновляем статус и показываем сообщение
            else:
                self.status.set("Ошибка операции")
                messagebox.showerror("Ошибка", result)

        # Планируем следующую проверку очереди
        self.root.after(100, self.process_events)

    # Подключение к серверу и регистрация по варианту 2
    def connect(self):
        # Читаем адрес и проверяем, что порт входит в допустимый диапазон
        try:
            host = self.host.get().strip()
            port = int(self.port.get())
            if not host or not 1 <= port <= 65535:
                raise ValueError("Некорректный адрес или порт")
        # Показываем ошибку ввода до запуска сетевой задачи
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        # Создаём подключение и регистрируемся в фоновом потоке
        def action():
            try:
                # Ограничиваем ожидание подключения и ответа при регистрации
                self.sock = socket.create_connection(
                    (host, port), timeout=10
                )
                # Открываем буфер чтения ответов и отправляем команду регистрации
                self.reader = self.sock.makefile("rb")
                send_message(self.sock, "hello 2")
                response = read_response(self.reader)
                # Проверяем точный ответ сервера на команду hello 2
                if response != "hello variant 2":
                    raise OSError(
                        f"Ошибка регистрации: {response}"
                    )
                # После регистрации отключаем таймаут сетевых операций
                self.sock.settimeout(None)
            # При сбое закрываем ресурсы и передаём ошибку обработчику фоновой задачи
            except Exception:
                self.close_connection()
                raise
        # Запускаем задачу подключения и отображаем её статус
        self.run_task(action, "Подключение к серверу...")

    # Завершение зарегистрированного сеанса
    def disconnect(self):
        def action():
            try:
                # Отправляем bye 2 и читаем подтверждение от сервера
                send_message(self.sock, "bye 2")
                response = read_response(self.reader)
                # Проверяем, что сервер действительно подтвердил завершение сеанса
                if response != "bye variant 2":
                    raise OSError(
                        f"Неожиданный ответ: {response}"
                    )
            # Закрываем соединение даже при ошибке ответа
            finally:
                self.close_connection()
        # Выполняем обмен с сервером в фоновом потоке
        self.run_task(action, "Отключение...")

    # Освобождение ресурсов TCP-соединения
    def close_connection(self):
        # Сначала закрываем объект, через который читали ответы сервера
        if self.reader is not None:
            try:
                self.reader.close()
            # Игнорируем ошибку закрытия и сбрасываем ссылку на объект чтения
            except OSError:
                pass
            self.reader = None
        # Затем закрываем сокет и сбрасываем его ссылку
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    # Чтение и проверка пароля перед отправкой команды
    def get_password(self):
        password = self.password.get()
        # Проверяем, что пароль непустой, без пробелов по краям, запятых и переводов строк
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
        # Возвращаем пароль в том виде, в котором его ввёл пользователь
        return password

    # Подготовка и отправка команды для обработки текста
    def text_action(self, command):
        # Проверяем пароль в потоке интерфейса до запуска фоновой операции
        try:
            password = self.get_password()
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        # Считываем всё поле без служебного перевода строки в конце виджета
        message = self.input_text.get("1.0", "end-1c")
        if command == "encrypt":
            # Кодируем байты UTF-8 в Base64, чтобы передать многострочный текст одной командой
            encoded = base64.b64encode(
                message.encode("utf-8")
            ).decode("ascii")
            # Помечаем закодированный текст для серверного обработчика
            argument = "@text:" + encoded
        else:
            # Для дешифрования передаём строку Base64 без пробелов по краям
            argument = "".join(message.split())
        # Обмен с сервером выполняем в фоновой задаче
        def action():
            # Формируем команду с аргументом и паролем через запятую
            request = f"{command} {argument}, {password}"
            send_message(self.sock, request)
            # Ждём одну строку ответа от сервера
            response = read_response(self.reader)
            # Преобразуем сообщение сервера об ошибке в исключение для интерфейса
            if response.startswith("error "):
                raise ValueError(response)
            # Проверяем, что ответ начинается с префикса успеха
            if not response.startswith("ok "):
                raise OSError("Некорректный ответ сервера")
            # Убираем префикс ok и оставляем результат
            result = response[3:]
            if command == "decrypt":
                # Разбираем JSON, чтобы восстановить текст вместе с переводами строк
                try:
                    result = json.loads(result)
                # Считаем некорректный JSON ошибкой протокола
                except ValueError as error:
                    raise OSError(
                        "Некорректный результат дешифрования"
                    ) from error
                # Проверяем, что JSON содержит строку
                if not isinstance(result, str):
                    raise OSError("Ожидалась строка")
            # Передаём готовый текст обработчику результата
            return result
        # Запускаем операцию и указываем, как вывести результат в интерфейсе
        self.run_task(
            action,
            "Обработка текста...",
            self.show_result
        )

    # Вывод результата обработки текста
    def show_result(self, result):
        # Заменяем прежнее содержимое поля результата
        self.output_text.delete("1.0", "end")
        self.output_text.insert("1.0", result)

    # Перенос результата в поле исходного текста
    def use_result(self):
        # Считываем результат без служебного перевода строки и заменяем исходный текст
        result = self.output_text.get("1.0", "end-1c")
        self.input_text.delete("1.0", "end")
        self.input_text.insert("1.0", result)

    # Выбор файлов и запуск команды шифрования или дешифрования
    def file_action(self, command):
        # Проверяем пароль до открытия файловых диалогов
        try:
            password = self.get_password()
        except ValueError as error:
            messagebox.showerror("Ошибка", str(error))
            return
        # Открываем диалог выбора исходного файла
        source = filedialog.askopenfilename(
            title="Выберите исходный файл"
        )
        # Отмена выбора завершает операцию до сетевого обмена
        if not source:
            return
        # Предлагаем имя результата на основе имени исходного файла
        name = Path(source).name
        if command == "encrypt":
            # Для шифрования добавляем расширение .enc
            default_name = name + ".enc"
        else:
            # При дешифровании убираем .enc или добавляем префикс restored_
            default_name = (
                name.removesuffix(".enc")
                if name.endswith(".enc")
                else "restored_" + name
            )
        # Предлагаем сохранить результат под подготовленным именем
        destination = filedialog.asksaveasfilename(
            title="Сохранить результат",
            initialfile=default_name
        )
        # Отмена сохранения завершает операцию до передачи файла
        if not destination:
            return
        # Передаём файл и сохраняем результат в фоне
        def action():
            transfer_file(
                self.sock,
                self.reader,
                command,
                source,
                destination,
                password
            )
            # Возвращаем путь, чтобы показать его после успешной операции
            return destination
        # Сообщаем пользователю, куда сохранён обработанный файл
        def success(path):
            messagebox.showinfo(
                "Готово",
                f"Файл сохранён:\n{path}"
            )
        # Запускаем передачу с отображением статуса и уведомлением об успехе
        self.run_task(
            action,
            "Передача и обработка файла...",
            success
        )

    # Закрытие окна и прерывание активной операции по подтверждению
    def close(self):
        # Если выполняется задача, сначала уточняем, можно ли её прервать
        if self.busy:
            cancel = messagebox.askyesno(
                "Выход",
                "Прервать текущую операцию и выйти?"
            )
            # При отказе пользователя оставляем окно открытым
            if not cancel:
                return
            # Откладываем закрытие окна до обработки результата фоновой задачи
            self.closing = True
            if self.sock is not None:
                try:
                    # Прерываем чтение и запись в сокете, чтобы разблокировать сетевую операцию
                    self.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            # Окно закроется после завершения рабочего потока и очистки ресурсов
            return
        # Если фоновой задачи нет, сразу закрываем соединение и окно
        self.close_connection()
        self.root.destroy()

# Запускаем графический клиент при прямом запуске файла
if __name__ == "__main__":
    # Создаём корневое окно и связываем его с клиентом
    root = tk.Tk()
    app = ClientGUI(root)
    # Запускаем цикл обработки событий Tkinter
    root.mainloop()
