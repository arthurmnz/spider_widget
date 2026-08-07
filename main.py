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

SPRITE_W = config["sprite"]["width"]
SPRITE_H = config["sprite"]["height"]

FPS = config["animation"]["fps"]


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


app = QApplication(sys.argv)

widget = SpiderWidget()
widget.show()

QTimer.singleShot(100, lambda: widget.move(0, 0))

sys.exit(app.exec())