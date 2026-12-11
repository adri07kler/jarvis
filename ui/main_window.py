import ctypes
import threading
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QLineEdit, QPushButton, QLabel,
    QSystemTrayIcon, QMenu, QApplication, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QAbstractNativeEventFilter
from PyQt6.QtGui import QIcon, QColor, QAction, QPixmap, QPainter, QBrush, QPen

from ui.face import JarvisFace
from core.brain import chat_with_ollama, route_query, load_config
from core.memory import load_memory, get_memory_context, add_fact
from core.voice import speak, listen
from core.system import get_system_summary
from core.opencode_agent import send_task
from core.actions import interpret as interpret_action, execute_confirmed


class Signals(QObject):
    response_ready = pyqtSignal(str)
    speaking_started = pyqtSignal()
    speaking_finished = pyqtSignal()
    opencode_response = pyqtSignal(str)
    log_message = pyqtSignal(str)
    confirm_request = pyqtSignal(str, object)
    hotkey_pressed = pyqtSignal()


# Constantes de la API nativa de Windows
WM_HOTKEY = 0x0312
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
VK_J = 0x4A


class WinHotkeyFilter(QAbstractNativeEventFilter):
    """Captura WM_HOTKEY del sistema (funciona globalmente, sin admin)."""

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.id = 1

    def nativeEventFilter(self, eventType, message):
        try:
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self.id:
                self.callback()
                return True, 0
        except Exception:
            pass
        return False, 0


class JarvisWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.memory = load_memory()
        self.chat_history = []
        self.is_dormido = False
        self.is_listening = False
        self.signals = Signals()
        self.signals.response_ready.connect(self._on_response)
        self.signals.speaking_started.connect(self._on_speaking_start)
        self.signals.speaking_finished.connect(self._on_speaking_stop)
        self.signals.opencode_response.connect(self._on_opencode_response)
        self.signals.log_message.connect(self._append_log)
        self.signals.confirm_request.connect(self._ask_confirm)
        self.signals.hotkey_pressed.connect(self._on_hotkey)
        self.pending_confirm = None

        self._setup_window()
        self._setup_ui()
        self._setup_tray()
        self._setup_hotkey()

        QTimer.singleShot(500, self._greet)

    def _setup_window(self):
        self.setWindowTitle("Jarvis")
        self.setMinimumSize(500, 700)
        self.resize(500, 700)
        self.setStyleSheet("""
            QMainWindow { background-color: #0a0e17; }
            QTextEdit {
                background-color: #0d1117;
                color: #c9d1d9;
                border: 1px solid #21262d;
                border-radius: 8px;
                padding: 10px;
                font-family: 'Segoe UI', monospace;
                font-size: 13px;
            }
            QLineEdit {
                background-color: #161b22;
                color: #c9d1d9;
                border: 1px solid #30363d;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
            }
            QLineEdit:focus { border-color: #00b4ff; }
            QPushButton {
                background-color: #21262d;
                color: #c9d1d9;
                border: 1px solid #30363d;
                border-radius: 8px;
                padding: 8px 16px;
                font-size: 12px;
            }
            QPushButton:hover { background-color: #30363d; border-color: #00b4ff; }
            QPushButton:pressed { background-color: #00b4ff; color: #0a0e17; }
            QLabel { color: #8b949e; font-size: 11px; }
        """)

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        self.face = JarvisFace()
        layout.addWidget(self.face, alignment=Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel("En linea")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        layout.addWidget(self.chat_display, stretch=1)

        log_label = QLabel("Registro de acciones")
        layout.addWidget(log_label)
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setMaximumHeight(90)
        self.log_display.setStyleSheet(
            "QTextEdit { background-color: #161b22; color: #58a6ff; border: 1px solid #21262d; font-size: 10px; }"
        )
        layout.addWidget(self.log_display)

        input_layout = QHBoxLayout()
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Escribe tu mensaje...")
        self.input_field.returnPressed.connect(self._send_message)
        input_layout.addWidget(self.input_field)

        self.send_btn = QPushButton("Enviar")
        self.send_btn.clicked.connect(self._send_message)
        input_layout.addWidget(self.send_btn)

        self.mic_btn = QPushButton("Mic")
        self.mic_btn.clicked.connect(self._listen_mic)
        input_layout.addWidget(self.mic_btn)

        layout.addLayout(input_layout)

        info_layout = QHBoxLayout()
        self.sys_label = QLabel("")
        info_layout.addWidget(self.sys_label)
        self.mem_label = QLabel("Memoria: 0 facts")
        info_layout.addStretch()
        info_layout.addWidget(self.mem_label)
        layout.addLayout(info_layout)

        self._update_info_timer = QTimer(self)
        self._update_info_timer.timeout.connect(self._update_info)
        self._update_info_timer.start(5000)

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self._create_icon())
        self.tray.setToolTip("Jarvis")

        menu = QMenu()
        show_action = QAction("Mostrar", self)
        show_action.triggered.connect(self._show_window)
        menu.addAction(show_action)

        pause_action = QAction("Pausar", self)
        pause_action.triggered.connect(self._toggle_sleep)
        menu.addAction(pause_action)

        menu.addSeparator()

        quit_action = QAction("Salir", self)
        quit_action.triggered.connect(self._quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _create_icon(self):
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QBrush(QColor(0, 180, 255)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(8, 12, 18, 12)
        painter.drawEllipse(38, 12, 18, 12)
        painter.setPen(QPen(QColor(0, 180, 255), 2))
        painter.drawArc(16, 35, 32, 15, 200 * 16, 140 * 16)
        painter.end()
        return QIcon(pixmap)

    def _setup_hotkey(self):
        self._hotkey_registered = False
        try:
            import ctypes.wintypes  # noqa
            user32 = ctypes.windll.user32
            # registrar en la ventana de Jarvis para que el despacho de WM_HOTKEY
            # sea directo/fiable; winId() fuerza la creacion del handle nativo
            hwnd = int(self.winId())
            if not user32.RegisterHotKey(hwnd, self._hotkey_id(), MOD_CONTROL | MOD_SHIFT, VK_J):
                self._hotkey_error = "RegisterHotKey devolvio falso"
                return
            self._hotkey_hwnd = hwnd
            self.hotkey_filter = WinHotkeyFilter(self.signals.hotkey_pressed.emit)
            QApplication.instance().installNativeEventFilter(self.hotkey_filter)
            self._hotkey_registered = True
            self._hotkey_error = None
        except Exception as e:
            self._hotkey_error = repr(e)

    @staticmethod
    def _hotkey_id():
        return 1

    def _unregister_hotkey(self):
        try:
            user32 = ctypes.windll.user32
            user32.UnregisterHotKey(getattr(self, "_hotkey_hwnd", None), self._hotkey_id())
        except Exception:
            pass

    def _on_hotkey(self):
        self._toggle_sleep()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _show_window(self):
        self.showNormal()
        self.activateWindow()

    def _toggle_sleep(self):
        self.is_dormido = not self.is_dormido
        self.face.set_sleeping(self.is_dormido)
        if self.is_dormido:
            self.status_label.setText("Dormido")
            self._play_audio_safe("Duermo. Despiertame cuando me necesites.")
            QTimer.singleShot(2000, self.hide)
        else:
            self.showNormal()
            self.activateWindow()
            self.status_label.setText("En linea")
            self._play_audio_safe("Buenas. Estoy listo.")

    def _greet(self):
        name = self.memory.get("user_name", "")
        greeting = self.config.get("personality", {}).get("greeting", "Hola. En que puedo ayudarle?")
        if name:
            greeting = f"Hola, {name}. {greeting.split('.', 1)[-1].strip()}" if "." in greeting else f"Hola, {name}."
        self._append_chat("Jarvis", greeting)
        self._play_audio_safe(greeting)
        if getattr(self, "_hotkey_registered", False):
            self._append_log("Hotkey Ctrl+Shift+J registrado OK")
        else:
            self._append_log(f"Hotkey FALLO: {getattr(self, '_hotkey_error', 'desconocido')}")

    def _send_message(self):
        text = self.input_field.text().strip()
        if not text:
            return
        self.input_field.clear()
        self._append_chat("Tu", text)
        self.chat_history.append({"role": "user", "content": text})
        self.status_label.setText("Pensando...")
        threading.Thread(target=self._process_input, args=(text,), daemon=True).start()

    def _listen_mic(self):
        if self.is_listening:
            return
        self.is_listening = True
        self.status_label.setText("Escuchando...")
        threading.Thread(target=self._listen_thread, daemon=True).start()

    def _listen_thread(self):
        text = listen(timeout=7, phrase_limit=10)
        self.is_listening = False
        if text:
            self.input_field.setText(text)
            QTimer.singleShot(100, self._send_message)
        else:
            self.signals.response_ready.emit("No te escuche bien. Intenta de nuevo.")

    def _process_input(self, text):
        lower = text.lower().strip()

        try:
            # Control de la maquina: interpretar accion
            action = interpret_action(text)
            if action:
                if action.kind == "deny":
                    self.signals.log_message.emit("BLOQUEADO: accion en lista negra.")
                    self.signals.response_ready.emit("No puedo hacer eso: es una accion bloqueada por seguridad.")
                    return
                if action.kind == "confirm":
                    self.pending_confirm = action
                    self.signals.confirm_request.emit(action.description, action)
                    return
                self.signals.log_message.emit(action.description)
                self.signals.response_ready.emit(action.description)
                return

            if any(kw in lower for kw in ["recuerda que", "recuerda esto", "guarda que"]):
                fact = text.split("que", 1)[-1].strip() if "que" in text.lower() else text
                key = fact.split()[0] if fact.split() else "general"
                add_fact(key, fact, self.config)
                self.signals.response_ready.emit(f"Voy a recordar: {fact}")
                return

            if "quien soy" in lower or "como me llamo" in lower:
                name = self.memory.get("user_name", "")
                if name:
                    self.signals.response_ready.emit(f"Usted es {name}.")
                else:
                    self.signals.response_ready.emit("No tengo ese dato. Como te llamas?")
                return

            if "me llamo" in lower or "mi nombre es" in lower:
                name = text.split("llamo")[-1].strip() if "llamo" in text.lower() else text.split("nombre es")[-1].strip()
                name = name.replace("soy", "").strip()
                self.memory["user_name"] = name
                from core.memory import save_memory
                save_memory(self.memory, self.config)
                self.signals.response_ready.emit(f"Entendido, {name}. Lo recordare.")
                return

            brain = route_query(text)
            if brain == "opencode":
                self.status_label.setText("Delegando a Opencode...")
                result = send_task(text)  # opencode_agent usa modo bajo demanda, sin puerto
                self.signals.opencode_response.emit(result)
            else:
                mem_ctx = get_memory_context()
                response = chat_with_ollama(self.chat_history[-20:], mem_ctx, self.config)
                self.signals.response_ready.emit(response)
        except Exception as e:
            import traceback
            self.signals.log_message.emit(f"Error interno: {e}")
            self.signals.response_ready.emit(f"Algo fallo al procesar: {e}")

    def _on_response(self, text):
        self._append_chat("Jarvis", text)
        self.chat_history.append({"role": "assistant", "content": text})
        self.status_label.setText("En linea")
        self._play_audio_safe(text)

    def _on_opencode_response(self, text):
        self._append_chat("Jarvis [Opencode]", text)
        self.chat_history.append({"role": "assistant", "content": text})
        self.status_label.setText("En linea")
        self._play_audio_safe("Tarea completada. Revisa los resultados.")

    def _append_log(self, msg):
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_display.append(f"[{ts}] {msg}")
        sb = self.log_display.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _ask_confirm(self, desc, action):
        box = QMessageBox(self)
        box.setWindowTitle("Confirmar accion")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText("Jarvis quiere:")
        box.setInformativeText(desc)
        accept = box.addButton("Aceptar", QMessageBox.ButtonRole.AcceptRole)
        reject = box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is accept:
            self._run_confirmed(action)
        else:
            self.pending_confirm = None
            self.signals.log_message.emit("Accion cancelada por el usuario.")
            self.signals.response_ready.emit("Cancelado.")

    def _run_confirmed(self, action):
        def _run():
            result = execute_confirmed(action)
            self.signals.log_message.emit(result)
            self.signals.response_ready.emit(result)
        threading.Thread(target=_run, daemon=True).start()

    def _on_speaking_start(self):
        self.face.set_speaking(True)

    def _on_speaking_stop(self):
        self.face.set_speaking(False)

    def _play_audio_safe(self, text):
        def _run():
            self.signals.speaking_started.emit()
            speak(text, self.config.get("voice", "es-MX-DaliaNeural"))
            self.signals.speaking_finished.emit()
        threading.Thread(target=_run, daemon=True).start()

    def _append_chat(self, sender, text):
        color = "#00b4ff" if sender.startswith("Jarvis") else "#7ee787"
        self.chat_display.append(
            f'<span style="color:{color}; font-weight:bold;">{sender}:</span> '
            f'<span style="color:#c9d1d9;">{text}</span>'
        )
        sb = self.chat_display.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _update_info(self):
        summary = get_system_summary()
        self.sys_label.setText(summary)
        facts_count = len(self.memory.get("facts", []))
        self.mem_label.setText(f"Memoria: {facts_count} facts")

    def _quit(self):
        self._unregister_hotkey()
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.tray.showMessage("Jarvis", "Sigue corriendo en background. Ctrl+Shift+J para mostrar.", QSystemTrayIcon.MessageIcon.Information, 2000)
