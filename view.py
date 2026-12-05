"""Спрайты, тайловый лист взрыва и отрисовка игрового поля."""

from math import cos, hypot, sin, sqrt, tau
from pathlib import Path
from random import Random

import pygame as pg

import settings as cfg
from model import Body, Game

BACKGROUND = Path(__file__).with_name("assets") / "nebula.jpg"
INK = (15, 11, 39)
WHITE = (244, 245, 255)
CYAN = (143, 226, 255)
AMBER = (255, 161, 67)
GREEN = (139, 255, 72)


def _outline(seed: int, center: int, radius: int) -> list:
    """Сгенерируйте многоугольный контур астероида с заданным зерном."""
    rng = Random(seed)
    points = []
    for index in range(19):
        angle = tau * index / 19
        distance = radius * rng.uniform(0.86, 1)
        points.append((center + distance * cos(angle),
                       center + distance * sin(angle)))
    return points


def _starfield() -> pg.Surface:
    """Загрузите неподвижный фон туманности."""
    return pg.transform.smoothscale(
        pg.image.load(BACKGROUND).convert(), cfg.SIZE
    )


def _debris(rocks: list[pg.Surface]) -> pg.Surface:
    """Соберите бесшовный полупрозрачный фоновый слой астероидов."""
    tile = pg.Surface(cfg.SIZE, pg.SRCALPHA)
    rng = Random(70)
    for _ in range(72):
        size = rng.choice((5, 6, 8, 10, 14, 19, 30))
        image = pg.transform.smoothscale(rng.choice(rocks), (size, size))
        image.set_alpha(rng.randint(45, 120))
        left = rng.randrange(cfg.WIDTH) - size // 2
        top = rng.randrange(cfg.HEIGHT) - size // 2
        for dx in (-cfg.WIDTH, 0, cfg.WIDTH):
            for dy in (-cfg.HEIGHT, 0, cfg.HEIGHT):
                tile.blit(image, (left + dx, top + dy))
    return tile


def _rock(style: int, radius: int) -> pg.Surface:
    """Постройте каменистый спрайт с освещением и кратерами."""
    center = radius + 2
    size = 2 * center
    image = pg.Surface((size, size), pg.SRCALPHA)
    pg.draw.polygon(image, WHITE, _outline(400 + style, center, radius))
    rng = Random(300 + style)
    grain = pg.Surface((15, 15))
    for y in range(15):
        for x in range(15):
            gray = rng.randrange(256)
            grain.set_at((x, y), (gray, gray, gray))
    height = pg.transform.smoothscale(grain, (size, size))
    craters = [(rng.uniform(-0.57, 0.57), rng.uniform(-0.57, 0.57),
                rng.uniform(0.11, 0.32)) for _ in range(8)]
    for y in range(2, size - 2):
        for x in range(2, size - 2):
            if not image.get_at((x, y)).a:
                continue
            px, py = (x - center) / radius, (y - center) / radius
            # Сферическое освещение плюс перепады карты высот дают рельеф.
            normal_z = sqrt(max(0, 1 - px * px - py * py))
            relief = height.get_at((x, y)).r
            slope = relief - height.get_at((x + 1, y + 1)).r
            shade = 88 + 72 * normal_z - 34 * (px + py) + 0.85 * slope
            shade += rng.randrange(-18, 19)
            for cx, cy, width in craters:
                distance = hypot(px - cx, (py - cy) * 1.18) / width
                distance += (relief - 128) / 800
                if distance < 1:
                    shade -= 49 * (1 - distance)
                elif distance < 1.21:
                    shade += 26 * (1.21 - distance) / 0.21
            value = max(22, min(242, round(shade)))
            image.set_at((x, y), (value, value, value + 5))
    return image


def _ship(thrusting: bool) -> pg.Surface:
    """Создайте изображение корабля с выбранным состоянием двигателя."""
    image = pg.Surface((72, 72), pg.SRCALPHA)
    if thrusting:
        pg.draw.polygon(image, (164, 60, 199), [(28, 29), (6, 36),
                                                (28, 43), (33, 36)])
        pg.draw.polygon(image, AMBER, [(29, 32), (11, 36), (29, 40)])
        pg.draw.polygon(image, WHITE, [(28, 34), (18, 36), (28, 38)])
    for y in (22, 50):
        panel = [(48, 36), (31, y), (19, y), (27, 36)]
        pg.draw.polygon(image, (103, 113, 141), panel)
        pg.draw.aalines(image, (218, 227, 247), True, panel)
        pg.draw.line(image, (217, 101, 80), (22, y), (29, y), 2)
    hull = [(36 + cfg.SHIP_NOSE, 36), (33, 43), (24, 40),
            (24, 32), (33, 29)]
    pg.draw.polygon(image, (172, 181, 203), hull)
    pg.draw.aalines(image, WHITE, True, hull)
    pg.draw.polygon(image, (42, 75, 120), [(46, 36), (34, 40), (34, 32)])
    pg.draw.line(image, CYAN, (36, 34), (42, 36))
    return image


def _rocket() -> pg.Surface:
    """Нарисуйте ракету с ярким наконечником и коротким следом."""
    image = pg.Surface((24, 14), pg.SRCALPHA)
    pg.draw.line(image, (90, 139, 151), (3, 7), (15, 7), 2)
    pg.draw.line(image, CYAN, (9, 7), (16, 7), 3)
    pg.draw.circle(image, WHITE, (15, 7), 2)
    return image


def _explosion_sheet() -> pg.Surface:
    """Соберите горизонтальный тайловый лист кадров взрыва."""
    tile = cfg.EXPLOSION_TILE
    center = pg.Vector2(tile // 2, tile // 2)
    sheet = pg.Surface((tile * cfg.EXPLOSION_FRAMES, tile), pg.SRCALPHA)
    rng = Random(21)
    sparks = [(pg.Vector2(1, 0).rotate(rng.uniform(0, 360)),
               rng.uniform(25, 68)) for _ in range(24)]
    lobes = [pg.Vector2(1, 0).rotate(angle)
             for angle in range(0, 360, 60)]
    for index in range(cfg.EXPLOSION_FRAMES):
        progress = index / cfg.EXPLOSION_FRAMES
        opacity = int(255 * (1 - progress))
        frame = pg.Surface((tile, tile), pg.SRCALPHA)
        heat = max(0, 1 - 1.65 * progress)
        radius = int(11 + progress * 18)
        for size in range(radius + 14, 0, -1):
            falloff = 1 - size / (radius + 15)
            alpha = int(235 * heat * falloff ** 1.5)
            pg.draw.circle(frame, (179, 54, 255, alpha), center, size)
        for ray in lobes:
            point = center + ray * (4 + 19 * progress)
            pg.draw.circle(frame, (255, 88, 52, int(184 * heat)),
                           point, max(1, int(9 * heat)))
            pg.draw.circle(frame, (*AMBER, int(220 * heat)),
                           point, max(1, int(7 * heat)))
        if heat:
            pg.draw.circle(frame, (255, 250, 172, int(255 * heat)),
                           center, max(1, int(10 * heat)))
        for ray, distance in sparks:
            tip = center + ray * (7 + progress * distance * 0.9)
            tail = tip - ray * (6 * (1 - progress))
            pg.draw.line(frame, (*AMBER, opacity), tip, tail, 2)
        sheet.blit(frame, (index * tile, 0))
    return sheet


class View:
    """Отрисовка игрового поля, интерфейса и заставки."""

    def __init__(self, screen: pg.Surface) -> None:
        """Подготовьте поверхности и шрифты после создания окна."""
        self.screen = screen
        self.splash = pg.Rect(0, 0, cfg.SPLASH_WIDTH, cfg.SPLASH_HEIGHT)
        self.splash.center = screen.get_rect().center
        self.background = _starfield()
        base_radius = cfg.ASTEROID_RADIUS[1]
        rocks = [_rock(style, base_radius)
                 for style in range(cfg.ASTEROID_STYLES)]
        self.rocks = {
            (style, radius): pg.transform.smoothscale(
                image, (2 * radius + 4, 2 * radius + 4)
            )
            for style, image in enumerate(rocks)
            for radius in range(cfg.ASTEROID_RADIUS[0],
                                base_radius + 1)
        }
        self.debris = _debris(rocks)
        self.offset = 0.0
        self.ships = {False: _ship(False), True: _ship(True)}
        self.rocket = _rocket()
        sheet = _explosion_sheet()
        tile = cfg.EXPLOSION_TILE
        self.bursts = [sheet.subsurface((index * tile, 0, tile, tile))
                       for index in range(cfg.EXPLOSION_FRAMES)]
        self.font = pg.font.Font(None, 29)
        self.hint = pg.font.Font(None, 18)
        self.label = pg.font.Font(None, 27)
        self.title = pg.font.Font(None, 70)
        self.title.set_bold(True)
        self.title.set_italic(True)
        self.panel = pg.Surface(self.splash.size, pg.SRCALPHA)
        self.panel.fill((24, 21, 86, 145))

    def draw(self, game: Game, dt: float, pointer: tuple[int, int]) -> None:
        """Обновите фоновый слой и нарисуйте текущее состояние игры."""
        self.offset = (self.offset - cfg.BACKGROUND_SPEED * dt) % cfg.WIDTH
        shift = int(self.offset)
        self.screen.blit(self.background, (0, 0))
        self.screen.blit(self.debris, (shift - cfg.WIDTH, 0))
        self.screen.blit(self.debris, (shift, 0))

        for asteroid in game.asteroids:
            self._body(self.rocks[asteroid.style, asteroid.radius], asteroid)
        for rocket in game.rockets:
            self._body(self.rocket, rocket)
        if game.ship is not None:
            self._body(self.ships[game.ship.thrusting], game.ship)
        for explosion in game.explosions:
            self._blit_wrapped(self.bursts[explosion.frame],
                               explosion.position)

        self._hud(game)
        if game.ship is None:
            self._menu(game.finished, self.splash.collidepoint(pointer))

    def _body(self, image: pg.Surface, body: Body) -> None:
        """Поверните изображение тела и отрисуйте его на торе."""
        sprite = pg.transform.rotozoom(image, -body.angle, 1)
        self._blit_wrapped(sprite, body.position)

    def _blit_wrapped(self, image: pg.Surface, position: pg.Vector2) -> None:
        """Покажите части спрайта, выступающие за противоположные края."""
        box = image.get_rect(center=(round(position.x), round(position.y)))
        x_offsets, y_offsets = [0], [0]
        if box.left < 0:
            x_offsets.append(cfg.WIDTH)
        if box.right > cfg.WIDTH:
            x_offsets.append(-cfg.WIDTH)
        if box.top < 0:
            y_offsets.append(cfg.HEIGHT)
        if box.bottom > cfg.HEIGHT:
            y_offsets.append(-cfg.HEIGHT)
        for dx in x_offsets:
            for dy in y_offsets:
                self.screen.blit(image, box.move(dx, dy))

    def _hud(self, game: Game) -> None:
        """Покажите жизни и счёт поверх космического фона."""
        counters = (
            (72, f"Жизни: {game.lives}"),
            (cfg.WIDTH - 72, f"Очки: {game.score}"),
        )
        for x, label in counters:
            text = self.font.render(label, True, GREEN)
            shade = self.font.render(label, True, INK)
            box = text.get_rect(midtop=(x, 12))
            self.screen.blit(shade, box.move(1, 2))
            self.screen.blit(text, box)

    def _menu(self, finished: bool, hover: bool) -> None:
        """Покажите заставку с действием для первого или нового раунда."""
        rect = self.splash
        self.screen.blit(self.panel, rect)
        border = (156, 190, 255) if hover else (102, 118, 195)
        pg.draw.rect(self.screen, border, rect, 1)
        if finished:
            subtitle = self.hint.render("РАУНД ЗАВЕРШЁН", True, AMBER)
            self.screen.blit(subtitle, subtitle.get_rect(
                center=(rect.centerx, rect.top + 45)))
        title = self.title.render("Астероиды", True, WHITE)
        shadow = self.title.render("Астероиды", True, (32, 25, 83))
        title_box = title.get_rect(center=(rect.centerx, rect.top + 109))
        self.screen.blit(shadow, title_box.move(2, 4))
        self.screen.blit(title, title_box)
        pg.draw.line(self.screen, border, (rect.centerx - 86, rect.top + 142),
                     (rect.centerx + 86, rect.top + 142))
        text = self.label.render(
            "Играть снова" if finished else "Нажмите, чтобы начать",
            True, CYAN if hover else WHITE,
        )
        self.screen.blit(text, text.get_rect(
            center=(rect.centerx, rect.top + 175)
        ))

        keys = self.hint.render(
            "Стрелки — полёт     Пробел — огонь", True, (220, 226, 255)
        )
        self.screen.blit(keys, keys.get_rect(
            center=(rect.centerx, rect.bottom - 34)))
