import ctypes
import random
import sys
import json
from pathlib import Path

from PySide6.QtCore import Qt, QRect, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget


with open("config.json") as f:
    config = json.load(f)

WIDTH = config["window"]["width"]
HEIGHT = config["window"]["height"]
PIN_TO_DESKTOP = config["window"].get("pin_to_desktop", False)

SPRITE_W = config["sprite"]["width"]
SPRITE_H = config["sprite"]["height"]

FPS = config["animation"]["fps"]

WM_SPAWN_WORKER = 0x052C
SMTO_NORMAL = 0x0000
SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010


def _configure_win32_api(user32, wintypes):
    """Configura assinaturas Win32 em ctypes para compatibilidade 32/64 bits."""
    wnd_enum_proc = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM,
    )

    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND

    user32.SendMessageTimeoutW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
        wintypes.UINT,
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t

    user32.EnumWindows.argtypes = [wnd_enum_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL

    user32.FindWindowExW.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
    ]
    user32.FindWindowExW.restype = wintypes.HWND

    user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
    user32.SetParent.restype = wintypes.HWND

    user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL

    return wnd_enum_proc


def _find_desktop_host_hwnd(user32, wnd_enum_proc, progman):
    """Localiza o WorkerW da área de trabalho ou faz fallback para Progman."""
    workerw_hwnd = None

    def enum_windows_callback(hwnd, _lparam):
        nonlocal workerw_hwnd
        shell_view = user32.FindWindowExW(hwnd, 0, "SHELLDLL_DefView", None)
        if not shell_view:
            return True

        # No Windows 11 24H2+, o WorkerW do papel de parede pode ser filho direto de Progman.
        if hwnd == progman:
            child_workerw = user32.FindWindowExW(progman, 0, "WorkerW", None)
            if child_workerw:
                workerw_hwnd = child_workerw
                return False

        sibling_workerw = user32.FindWindowExW(0, hwnd, "WorkerW", None)
        if sibling_workerw:
            workerw_hwnd = sibling_workerw
            return False

        return True

    callback = wnd_enum_proc(enum_windows_callback)
    user32.EnumWindows(callback, 0)

    if not workerw_hwnd:
        workerw_hwnd = user32.FindWindowExW(progman, 0, "WorkerW", None)

    return workerw_hwnd or progman


def pin_to_windows_desktop(widget):
    """Anexa o widget à camada da área de trabalho do Windows (WorkerW/Progman)."""
    if sys.platform != "win32":
        return False

    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        wnd_enum_proc = _configure_win32_api(user32, wintypes)

        progman = user32.FindWindowW("Progman", None)
        if not progman:
            print(
                "Aviso: janela Progman não encontrada; não foi possível fixar o widget na área de trabalho."
            )
            return False

        result = ctypes.c_size_t()
        sent = user32.SendMessageTimeoutW(
            progman,
            WM_SPAWN_WORKER,
            0,
            0,
            SMTO_NORMAL,
            1000,
            ctypes.byref(result),
        )
        if not sent:
            print(
                "Aviso: falha ao enviar mensagem 0x052C para Progman; tentando localizar WorkerW/Progman mesmo assim."
            )

        target_hwnd = _find_desktop_host_hwnd(user32, wnd_enum_proc, progman)
        if not target_hwnd:
            print(
                "Aviso: nenhuma janela WorkerW ou Progman encontrada para fixar o widget."
            )
            return False

        child_hwnd = int(widget.winId())
        if not child_hwnd:
            print(
                "Aviso: identificador de janela (winId) inválido; não foi possível fixar o widget."
            )
            return False

        kernel32 = getattr(ctypes.windll, "kernel32", None)
        if kernel32 is not None:
            kernel32.SetLastError.argtypes = [wintypes.DWORD]
            kernel32.GetLastError.restype = wintypes.DWORD
            kernel32.SetLastError(0)

        prev_parent = user32.SetParent(child_hwnd, target_hwnd)
        if not prev_parent and kernel32 is not None:
            last_error = kernel32.GetLastError()
            if isinstance(last_error, int) and last_error != 0:
                print(
                    f"Aviso: SetParent falhou ao fixar widget na área de trabalho (erro Win32: {last_error})."
                )
                return False

        user32.SetWindowPos(
            child_hwnd,
            None,
            0,
            0,
            0,
            0,
            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
        )
        widget.move(0, 0)
        return True
    except Exception as exc:
        print(f"Aviso: erro ao fixar widget na área de trabalho do Windows: {exc}")
        return False


class SpiderWidget(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
    Qt.FramelessWindowHint
    | Qt.WindowStaysOnBottomHint
    | Qt.Tool
    | Qt.WindowDoesNotAcceptFocus
)

        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        # opcional: deixa os cliques passarem através do widget
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

        self.move(0, 0)

        # -----------------------------
        # Carrega todas as animações
        # -----------------------------

        self.animations = {
            "idle": self.load_animation("idle"),
            "blink": self.load_animation("blink"),
            "say_hi": self.load_animation("say_hi"),
        }

        self.current_animation = "idle"
        self.frames = self.animations["idle"]

        self.frame = 0

        # velocidade de cada animação
        self.animation_fps = {
            "idle": 10,
            "blink": 8,
            "say_hi": 8,
        }

        self.frame_elapsed = 0

        # peso das animações
        self.random_animations = [
            ("blink", 60),
            ("say_hi", 15),
        ]

        self.idle_time = 0
        self.next_animation = random.randint(50, 100)   


        self.timer = QTimer()
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(int(1000 / FPS))

    def load_animation(self, name):

        folder = Path("assets") / name

        frames = []

        for file in sorted(folder.glob("*.png")):
            frames.append(QPixmap(str(file)))

        if len(frames) == 0:
            raise Exception(f"Nenhum sprite encontrado em {folder}")

        return frames

    def play(self, animation):
        if animation not in self.animations:
            return
        
        print("Trocando para:", animation)

        self.current_animation = animation

        self.frames = self.animations[animation]

        self.frame = 0

        self.frame_elapsed = 0

        self.update()

    def choose_random_animation(self):

        animation = random.choices(
            [a for a, _ in self.random_animations],
            weights=[w for _, w in self.random_animations],
            k=1,
        )[0]

        print("Escolheu:", animation)

        self.play(animation)

    def update_animation(self):

        delta = 1 / FPS
        self.frame_elapsed += delta


        # controla velocidade dos frames

        frame_duration = 1 / self.animation_fps[self.current_animation]

        if self.frame_elapsed >= frame_duration:

            self.frame_elapsed = 0

            self.frame += 1

            if self.frame >= len(self.frames):

                if self.current_animation == "idle":
                    self.frame = 0
                else:
                    self.play("idle")


        # controla tempo parado

        if self.current_animation == "idle":

            self.idle_time += 1


            if self.idle_time >= self.next_animation:

                self.idle_time = 0

                self.next_animation = random.randint(50,100)

                self.choose_random_animation()


        self.update()

    def paintEvent(self, event):

        if not self.frames:
            return

        if self.frame >= len(self.frames):
            self.frame = 0

        painter = QPainter(self)

        sprite = self.frames[self.frame]

        x = (WIDTH - SPRITE_W) // 2
        y = 0

        painter.drawPixmap(
            QRect(
                x,
                y,
                SPRITE_W,
                SPRITE_H,
            ),
            sprite,
        )

        painter.end()


def main():
    """Inicializa a aplicação Qt, exibe o widget e fixa na área de trabalho quando configurado."""
    app = QApplication(sys.argv)

    widget = SpiderWidget()
    widget.show()

    if PIN_TO_DESKTOP:
        pin_to_windows_desktop(widget)

    QTimer.singleShot(100, lambda: widget.move(0, 0))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
