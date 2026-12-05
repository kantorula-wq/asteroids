"""Спрайты, тайловый лист взрыва и отрисовка игрового поля."""

from math import cos, sin, tau
from random import Random

import pygame as pg

import settings as cfg
from model import Body, Game

INK = (9, 17, 33)
WHITE = (230, 245, 249)
MUTED = (150, 178, 194)
CYAN = (100, 235, 219)
AMBER = (253, 183, 103)
LINE = (45, 70, 90)


def _outline(seed: int, center: int, radius: int) -> list:
    """Сгенерируйте многоугольный контур астероида с заданным зерном."""
    rng = Random(seed)
    points = []
    for index in range(11):
        angle = tau * index / 11
        distance = radius * rng.uniform(0.82, 1)
        points.append((center + distance * cos(angle),
                       center + distance * sin(angle)))
    return points


def _starfield() -> pg.Surface:
    """Постройте неподвижный фон со звёздами и мягким свечением."""
    surface = pg.Surface(cfg.SIZE).convert()
    for y in range(cfg.HEIGHT):
        band = max(0, 1 - abs(y / cfg.HEIGHT - 0.62) * 1.8)
        shade = tuple(base + int(band * light)
                      for base, light in zip(INK, (4, 17, 21)))
        pg.draw.line(surface, shade, (0, y), (cfg.WIDTH, y))

    rng = Random(31)
    for _ in range(440):
        x, y = rng.randrange(cfg.WIDTH), rng.randrange(cfg.HEIGHT)
        light = rng.randint(55, 166)
        color = light - 18, light, min(255, light + 23)
        surface.set_at((x, y), color)
        if light > 163:
            pg.draw.line(surface, color, (x - 2, y), (x + 2, y))
            pg.draw.line(surface, color, (x, y - 2), (x, y + 2))
    return surface


def _debris() -> pg.Surface:
    """Соберите бесшовный полупрозрачный фоновый слой астероидов."""
    tile = pg.Surface(cfg.SIZE, pg.SRCALPHA)
    rng = Random(70)
    for index in range(23):
        radius = rng.randint(14, 53)
        image = pg.Surface((2 * radius, 2 * radius), pg.SRCALPHA)
        points = _outline(index, radius, radius - 1)
        pg.draw.polygon(image, (64, 112, 137, 45), points)
        pg.draw.polygon(image, (94, 149, 168, 49), points, 1)
        left = rng.randrange(cfg.WIDTH) - radius
        top = rng.randrange(cfg.HEIGHT) - radius
        for dx in (-cfg.WIDTH, 0, cfg.WIDTH):
            for dy in (-cfg.HEIGHT, 0, cfg.HEIGHT):
                tile.blit(image, (left + dx, top + dy))
    return tile


def _rock(style: int, radius: int) -> pg.Surface:
    """Нарисуйте астероид с гранями и небольшими кратерами."""
    center = radius + 2
    image = pg.Surface((2 * center, 2 * center), pg.SRCALPHA)
    points = _outline(400 + style, center, radius)
    hub = (center - radius * 0.19, center - radius * 0.13)
    for index, point in enumerate(points):
        color = (74 + index * 6, 82 + index * 6, 100 + index * 5)
        pg.draw.polygon(image, color, (hub, point, points[index - 1]))
    pg.draw.polygon(image, (185, 183, 194), points, 2)

    rng = Random(style)
    for _ in range(4):
        x = center + rng.randint(-radius // 2, radius // 2)
        y = center + rng.randint(-radius // 2, radius // 2)
        crater = rng.randint(max(2, radius // 9), radius // 5)
        pg.draw.circle(image, (159, 158, 175), (x, y + 1), crater)
        pg.draw.circle(image, (71, 76, 96), (x, y), crater)
    return image


def _ship(thrusting: bool) -> pg.Surface:
    """Создайте изображение корабля с выбранным состоянием двигателя."""
    image = pg.Surface((72, 72), pg.SRCALPHA)
    if thrusting:
        pg.draw.polygon(image, AMBER, [(27, 31), (7, 36), (27, 41)])
        pg.draw.polygon(image, WHITE, [(27, 34), (15, 36), (27, 38)])
    hull = [(36 + cfg.SHIP_NOSE, 36), (23, 50), (31, 36), (23, 22)]
    pg.draw.polygon(image, (47, 104, 132), hull)
    pg.draw.polygon(image, WHITE, hull, 2)
    pg.draw.polygon(image, CYAN, [(47, 36), (34, 40), (34, 32)])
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
    sparks = [(rng.uniform(0, 360), rng.uniform(25, 68))
              for _ in range(20)]
    for index in range(cfg.EXPLOSION_FRAMES):
        progress = index / cfg.EXPLOSION_FRAMES
        opacity = int(255 * (1 - progress))
        frame = pg.Surface((tile, tile), pg.SRCALPHA)
        pg.draw.circle(frame, (*AMBER, opacity // 2), center,
                       int(7 + progress * 55), 2)
        pg.draw.circle(frame, (*WHITE, opacity), center,
                       max(1, int(13 * (1 - progress) ** 2)))
        for angle, distance in sparks:
            ray = pg.Vector2(1, 0).rotate(angle)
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
        self.debris = _debris()
        self.offset = 0.0
        self.rocks = {
            (style, radius): _rock(style, radius)
            for style in range(cfg.ASTEROID_STYLES)
            for radius in range(cfg.ASTEROID_RADIUS[0],
                                cfg.ASTEROID_RADIUS[1] + 1)
        }
        self.ships = {False: _ship(False), True: _ship(True)}
        self.rocket = _rocket()
        sheet = _explosion_sheet()
        tile = cfg.EXPLOSION_TILE
        self.bursts = [sheet.subsurface((index * tile, 0, tile, tile))
                       for index in range(cfg.EXPLOSION_FRAMES)]
        self.font = pg.font.Font(None, 21)
        self.hint = pg.font.Font(None, 19)
        self.label = pg.font.Font(None, 24)
        self.number = pg.font.Font(None, 35)
        self.title = pg.font.Font(None, 76)
        self.title.set_bold(True)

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
        """Покажите число жизней и очки на контрастных подложках."""
        counters = (
            (24, "ЖИЗНИ", game.lives),
            (cfg.WIDTH - 170, "ОЧКИ", game.score),
        )
        for x, label, value in counters:
            rect = pg.Rect(x, 20, 146, 44)
            pg.draw.rect(self.screen, INK, rect, border_radius=8)
            pg.draw.rect(self.screen, LINE, rect, 1, border_radius=8)
            name = self.font.render(label, True, MUTED)
            number = self.number.render(str(value), True, WHITE)
            self.screen.blit(name, name.get_rect(midleft=(x + 13, 43)))
            self.screen.blit(number, number.get_rect(midright=(
                rect.right - 13, 42,
            )))

    def _menu(self, finished: bool, hover: bool) -> None:
        """Покажите заставку с действием для первого или нового раунда."""
        rect = self.splash
        pg.draw.rect(self.screen, INK, rect, border_radius=16)
        border = CYAN if hover else LINE
        pg.draw.rect(self.screen, border, rect, 1, border_radius=16)
        if finished:
            subtitle = self.font.render("РАУНД ЗАВЕРШЁН", True, AMBER)
            self.screen.blit(subtitle, subtitle.get_rect(
                center=(rect.centerx, rect.top + 44)))
        title = self.title.render("Астероиды", True, WHITE)
        self.screen.blit(title, title.get_rect(
            center=(rect.centerx, rect.top + 100)))

        action = pg.Rect(0, 0, 226, 44)
        action.center = rect.centerx, rect.top + 165
        pg.draw.rect(self.screen, CYAN if hover else (41, 87, 100),
                     action, border_radius=8)
        text = self.label.render(
            "Играть снова" if finished else "Начать игру",
            True, INK if hover else WHITE,
        )
        self.screen.blit(text, text.get_rect(center=action.center))

        keys = self.hint.render(
            "Влево / вправо — поворот   Вверх — тяга   Пробел — огонь",
            True, MUTED,
        )
        self.screen.blit(keys, keys.get_rect(
            center=(rect.centerx, rect.bottom - 34)))
