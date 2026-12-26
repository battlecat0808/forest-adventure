"""Particle and floating combat/pickup text system."""

import math
import random
from dataclasses import dataclass
from typing import List, Tuple

import pygame


@dataclass
class Particle:
    """Represents a single short-lived visual particle (wood chip, spark, ember)."""

    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: Tuple[int, int, int]
    life: float
    max_life: float
    gravity: float = 180.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.vx *= max(0.0, 1.0 - 2.5 * dt)
        return self.life > 0.0

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        ratio = max(0.0, min(1.0, self.life / self.max_life))
        r = max(1, int(self.radius * (0.4 + 0.6 * ratio)))
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        pygame.draw.circle(surface, self.color, (sx, sy), r)


@dataclass
class FloatingText:
    """Floating status popup (+1 Wood, -15, UPGRADE!, FULL!)."""

    x: float
    y: float
    text: str
    color: Tuple[int, int, int]
    life: float = 0.85
    max_life: float = 0.85
    vy: float = -42.0

    def update(self, dt: float) -> bool:
        self.life -= dt
        self.y += self.vy * dt
        return self.life > 0.0

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_x: float,
        cam_y: float,
    ) -> None:
        alpha = int(255 * max(0.0, min(1.0, self.life / self.max_life)))
        label = font.render(self.text, True, self.color)
        label.set_alpha(alpha)
        sx = int(self.x - cam_x - label.get_width() // 2)
        sy = int(self.y - cam_y)
        surface.blit(label, (sx, sy))


class ParticleSystem:
    """Manages active particles and floating popups with a fixed memory cap."""

    def __init__(self, max_particles: int = 240) -> None:
        self.max_particles = max_particles
        self.particles: List[Particle] = []
        self.texts: List[FloatingText] = []

    def emit_burst(
        self,
        x: float,
        y: float,
        color: Tuple[int, int, int],
        count: int = 8,
        speed: float = 130.0,
        radius: float = 4.0,
        gravity: float = 220.0,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            mag = random.uniform(0.35 * speed, speed)
            vx = math.cos(angle) * mag
            vy = math.sin(angle) * mag - 45.0
            life = random.uniform(0.28, 0.58)
            if len(self.particles) >= self.max_particles:
                self.particles.pop(0)
            self.particles.append(
                Particle(x, y, vx, vy, radius, color, life, life, gravity)
            )

    def emit_ember(self, x: float, y: float) -> None:
        if len(self.particles) >= self.max_particles:
            self.particles.pop(0)
        color = random.choice([(251, 191, 36), (245, 158, 11), (249, 115, 22)])
        self.particles.append(
            Particle(
                x + random.uniform(-16, 16),
                y + random.uniform(-8, 8),
                random.uniform(-16, 16),
                random.uniform(-55, -25),
                random.uniform(2.0, 4.0),
                color,
                0.7,
                0.7,
                gravity=-15.0,
            )
        )

    def add_text(
        self, x: float, y: float, text: str, color: Tuple[int, int, int]
    ) -> None:
        self.texts.append(FloatingText(x, y, text, color))

    def update(self, dt: float) -> None:
        self.particles = [p for p in self.particles if p.update(dt)]
        self.texts = [t for t in self.texts if t.update(dt)]

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        cam_x: float,
        cam_y: float,
    ) -> None:
        for particle in self.particles:
            particle.draw(surface, cam_x, cam_y)
        for item in self.texts:
            item.draw(surface, font, cam_x, cam_y)
