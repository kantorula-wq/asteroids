"""Запуск игры «Астероиды» и обработка ввода."""

import pygame as pg

import settings as cfg
from model import Game
from view import View


class App:
    """Свяжите окно, клавиатуру и мышь с моделью игры."""

    def __init__(self) -> None:
        """Создайте окно и подготовьте игровой цикл."""
        screen = pg.display.set_mode(cfg.SIZE)
        pg.display.set_caption("Астероиды")
        self.game = Game()
        self.view = View(screen)
        self.running = True
        self.fire_pressed = False

    def handle_event(self, event: pg.event.Event) -> None:
        """Обработайте выход, быстрый выстрел и щелчок по заставке."""
        if event.type == pg.QUIT:
            self.running = False
        elif event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE:
                self.running = False
            elif event.key == pg.K_SPACE and self.game.ship is not None:
                self.fire_pressed = True
        elif event.type == pg.MOUSEBUTTONDOWN:
            if (event.button == 1 and self.game.ship is None
                    and self.view.splash.collidepoint(event.pos)):
                self.game.start()
                self.fire_pressed = False

    def run(self) -> None:
        """Опросите ввод, обновите физику и нарисуйте кадр до выхода."""
        clock = pg.time.Clock()
        lag = 0.0
        while self.running:
            dt = min(clock.tick(cfg.FPS) / 1000, cfg.MAX_FRAME_TIME)
            for event in pg.event.get():
                self.handle_event(event)
            if not self.running:
                break

            keys = pg.key.get_pressed()
            turn = int(keys[pg.K_RIGHT]) - int(keys[pg.K_LEFT])
            lag += dt
            # Малые одинаковые шаги удерживают физику и столкновения
            # стабильными при небольших задержках отрисовки.
            while lag >= cfg.PHYSICS_STEP:
                self.game.update(
                    cfg.PHYSICS_STEP, turn, keys[pg.K_UP],
                    keys[pg.K_SPACE] or self.fire_pressed,
                )
                self.fire_pressed = False
                lag -= cfg.PHYSICS_STEP

            self.view.draw(self.game, dt, pg.mouse.get_pos())
            pg.display.flip()


def main() -> None:
    """Запустите приложение и освободите ресурсы pygame при выходе."""
    pg.display.init()
    pg.font.init()
    try:
        App().run()
    finally:
        pg.quit()


if __name__ == "__main__":
    main()
