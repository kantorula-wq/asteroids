"""Объекты и правила игры на тороидальном поле."""

from dataclasses import dataclass
from random import Random

from pygame import Vector2

import settings as cfg


@dataclass
class Body:
    """Тело с положением, скоростями и радиусом столкновения."""

    position: Vector2
    velocity: Vector2
    radius: int
    angle: float = 0
    spin: float = 0

    def move(self, dt: float) -> None:
        """Сдвиньте и поверните объект за шаг dt в секундах."""
        self.position += self.velocity * dt
        self.position.x %= cfg.WIDTH
        self.position.y %= cfg.HEIGHT
        self.angle = (self.angle + self.spin * dt) % 360

    def touches(self, other: "Body") -> bool:
        """Проверьте пересечение радиусов с учётом перехода через края."""
        delta = self.position - other.position
        # Сдвиг на полразмера выбирает ближайшую копию на каждой оси тора.
        dx = (delta.x + cfg.WIDTH / 2) % cfg.WIDTH - cfg.WIDTH / 2
        dy = (delta.y + cfg.HEIGHT / 2) % cfg.HEIGHT - cfg.HEIGHT / 2
        return dx * dx + dy * dy <= (self.radius + other.radius) ** 2

    def direction(self) -> Vector2:
        """Верните единичный вектор вдоль ориентации объекта."""
        return Vector2(1, 0).rotate(self.angle)


@dataclass
class Ship(Body):
    """Управляемый корабль с двигателем."""

    thrusting: bool = False

    def steer(self, turn: int, thrust: bool, dt: float) -> None:
        """Примените поворот, тягу либо торможение и переместите корабль."""
        self.thrusting = thrust
        self.spin = turn * cfg.TURN_SPEED
        heading = Vector2(1, 0).rotate(self.angle + self.spin * dt)
        if thrust:
            self.velocity += heading * cfg.THRUST * dt
            if self.velocity.length() > cfg.SHIP_MAX_SPEED:
                self.velocity.scale_to_length(cfg.SHIP_MAX_SPEED)
        else:
            speed = self.velocity.length()
            # Торможение никогда не меняет направление вектора скорости.
            if speed <= cfg.BRAKE * dt:
                self.velocity.update(0, 0)
            else:
                self.velocity.scale_to_length(speed - cfg.BRAKE * dt)
        self.move(dt)


@dataclass
class Asteroid(Body):
    """Астероид с одним из вариантов формы."""

    style: int = 0


@dataclass
class Rocket(Body):
    """Ракета с ограниченным временем полёта."""

    remaining: float = cfg.ROCKET_LIFETIME


@dataclass
class Explosion:
    """Взрыв с положением и временем с начала анимации."""

    position: Vector2
    age: float = 0

    @property
    def frame(self) -> int:
        """Верните номер кадра, соответствующего возрасту взрыва."""
        return int(self.age * cfg.EXPLOSION_FPS)


class Game:
    """Состояние раунда, появление тел и разрешение столкновений."""

    def __init__(self, rng: Random | None = None) -> None:
        """Подготовьте стартовое состояние с видимой заставкой."""
        self.rng = rng if rng is not None else Random()
        self.ship: Ship | None = None
        self.asteroids: list[Asteroid] = []
        self.rockets: list[Rocket] = []
        self.explosions: list[Explosion] = []
        self.lives = cfg.START_LIVES
        self.score = 0
        self.finished = False
        self._spawn_timer = 0.0
        self._shot_timer = 0.0

    def start(self) -> None:
        """Начните новый раунд и сбросьте результаты предыдущего."""
        self.ship = self._new_ship()
        self.asteroids.clear()
        self.rockets.clear()
        self.explosions.clear()
        self.lives = cfg.START_LIVES
        self.score = 0
        self.finished = False
        self._spawn_timer = cfg.SPAWN_INTERVAL
        self._shot_timer = 0.0

    @staticmethod
    def _new_ship() -> Ship:
        """Создайте неподвижный корабль в центре поля."""
        return Ship(
            Vector2(cfg.WIDTH / 2, cfg.HEIGHT / 2),
            Vector2(),
            cfg.SHIP_RADIUS,
            angle=-90,
        )

    def update(self, dt: float, turn: int, thrust: bool, fire: bool) -> None:
        """Продвиньте симуляцию на dt секунд с заданным управлением."""
        for explosion in self.explosions:
            explosion.age += dt
        self.explosions = [
            item for item in self.explosions
            if item.frame < cfg.EXPLOSION_FRAMES
        ]

        ship = self.ship
        if ship is None:
            return

        ship.steer(turn, thrust, dt)
        self._shot_timer = max(0.0, self._shot_timer - dt)
        if fire and self._shot_timer == 0:
            self._launch(ship)
            self._shot_timer = cfg.SHOT_INTERVAL

        for asteroid in self.asteroids:
            asteroid.move(dt)
        for rocket in self.rockets:
            rocket.move(min(dt, rocket.remaining))
            rocket.remaining -= dt
        # Учитываем попадания на последнем отрезке полёта до удаления ракет.
        self._hit_asteroids()
        self.rockets = [rocket for rocket in self.rockets
                        if rocket.remaining > 0]

        self._hit_ship(ship)
        if self.ship is None:
            return

        self._spawn_timer -= dt
        if self._spawn_timer <= 0:
            self._spawn_timer += cfg.SPAWN_INTERVAL
            if len(self.asteroids) < cfg.MAX_ASTEROIDS:
                self._spawn(self.ship)

    def _launch(self, ship: Ship) -> None:
        """Выпустите ракету из носа корабля вдоль его ориентации."""
        heading = ship.direction()
        position = ship.position + heading * cfg.SHIP_NOSE
        position.x %= cfg.WIDTH
        position.y %= cfg.HEIGHT
        self.rockets.append(Rocket(
            position, heading * cfg.ROCKET_SPEED, cfg.ROCKET_RADIUS,
            angle=ship.angle,
        ))

    def _spawn(self, ship: Ship) -> None:
        """Добавьте случайный астероид на безопасном расстоянии."""
        angle = self.rng.uniform(0, 360)
        speed = self.rng.uniform(*cfg.ASTEROID_SPEED)
        spin = self.rng.uniform(*cfg.ASTEROID_SPIN) * self.rng.choice((-1, 1))
        asteroid = Asteroid(
            Vector2(),
            Vector2(speed, 0).rotate(angle),
            self.rng.randint(*cfg.ASTEROID_RADIUS),
            angle=angle,
            spin=spin,
            style=self.rng.randrange(cfg.ASTEROID_STYLES),
        )
        safety_zone = Body(ship.position, Vector2(), cfg.SPAWN_CLEARANCE)
        while True:
            asteroid.position.update(
                self.rng.randrange(cfg.WIDTH), self.rng.randrange(cfg.HEIGHT)
            )
            if not asteroid.touches(safety_zone):
                self.asteroids.append(asteroid)
                return

    def _burst(self, asteroid: Asteroid) -> None:
        """Уберите астероид и поставьте взрыв на его место."""
        self.asteroids.remove(asteroid)
        self.explosions.append(Explosion(asteroid.position.copy()))

    def _hit_asteroids(self) -> None:
        """Превратите попадания ракет в очки и взрывы."""
        for rocket in self.rockets[:]:
            for asteroid in self.asteroids:
                if rocket.touches(asteroid):
                    self._burst(asteroid)
                    self.rockets.remove(rocket)
                    self.score += 1
                    break

    def _hit_ship(self, ship: Ship) -> None:
        """Обработайте потерю жизни либо завершите раунд при нуле."""
        for asteroid in self.asteroids:
            if ship.touches(asteroid):
                self._burst(asteroid)
                if self.lives > 0:
                    self.lives -= 1
                    self.ship = self._new_ship()
                else:
                    self.ship = None
                    self.finished = True
                    self.asteroids.clear()
                    self.rockets.clear()
                return
