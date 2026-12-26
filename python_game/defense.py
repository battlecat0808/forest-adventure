"""Camp perimeter defenses (Walls, Arrow Towers, and Projectiles)."""

import math
from typing import Optional, Set

import pygame

from .settings import CAMP_CENTER_X, CAMP_CENTER_Y


class Projectile:
    """Represents player arrows, mage bolts, tower arrows, mercenary bolts, and boss thorns."""

    def __init__(
        self,
        x: float,
        y: float,
        angle: float,
        speed: float,
        damage: float,
        kind: str,
        life: float = 0.9,
        aoe_radius: float = 0.0,
        pierce: bool = False,
        max_allowed_radius: Optional[float] = None,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.damage = damage
        self.kind = kind
        self.life = life
        self.aoe_radius = aoe_radius
        self.pierce = pierce
        self.max_allowed_radius = max_allowed_radius
        self.hit_ids: Set[int] = set()
        self.alive: bool = True

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if self.life <= 0.0:
            self.alive = False
            return
        if self.max_allowed_radius is not None:
            if math.hypot(self.x - CAMP_CENTER_X, self.y - CAMP_CENTER_Y) > self.max_allowed_radius:
                self.alive = False

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        angle = math.atan2(self.vy, self.vx)

        if self.kind in ("mage_bolt", "merc_mage"):
            pygame.draw.circle(surface, (192, 132, 252), (sx, sy), 8)
            pygame.draw.circle(surface, (243, 232, 255), (sx, sy), 4)
        elif self.kind == "boss_frost":
            ca, sa = math.cos(angle), math.sin(angle)
            pts = [
                (int(sx + ca * 13), int(sy + sa * 13)),
                (int(sx - ca * 7 + sa * 5), int(sy - sa * 7 - ca * 5)),
                (int(sx - ca * 11), int(sy - sa * 11)),
                (int(sx - ca * 7 - sa * 5), int(sy - sa * 7 + ca * 5)),
            ]
            pygame.draw.polygon(surface, (125, 211, 252), pts)
            pygame.draw.polygon(surface, (240, 249, 255), pts, 2)
        elif self.kind == "boss_thorn":
            ca, sa = math.cos(angle), math.sin(angle)
            pts = [
                (int(sx + ca * 11), int(sy + sa * 11)),
                (int(sx - ca * 8 + sa * 5), int(sy - sa * 8 - ca * 5)),
                (int(sx - ca * 4), int(sy - sa * 4)),
                (int(sx - ca * 8 - sa * 5), int(sy - sa * 8 + ca * 5)),
            ]
            pygame.draw.polygon(surface, (239, 68, 68), pts)
            pygame.draw.polygon(surface, (127, 29, 29), pts, 2)
        else:
            color = (253, 224, 71) if self.kind == "tower_arrow" else (134, 239, 172)
            ex = int(sx - math.cos(angle) * 13)
            ey = int(sy - math.sin(angle) * 13)
            pygame.draw.line(surface, color, (ex, ey), (sx, sy), 3)
            pygame.draw.circle(surface, (248, 250, 252), (sx, sy), 3)


class WallSegment:
    """Destructible circular palisade wall protecting the Camp Furnace."""

    def __init__(self, angle: float, radius: float, max_hp: float, tier: int) -> None:
        self.angle = angle
        self.radius = radius
        self.max_hp = max_hp
        self.hp = max_hp
        self.tier = tier
        self.alive: bool = True

    @property
    def x(self) -> float:
        return CAMP_CENTER_X + math.cos(self.angle) * self.radius

    @property
    def y(self) -> float:
        return CAMP_CENTER_Y + math.sin(self.angle) * self.radius

    def reposition(self, radius: float) -> None:
        self.radius = radius

    def take_damage(self, amount: float) -> None:
        if not self.alive:
            return
        self.hp = max(0.0, self.hp - amount)
        if self.hp <= 0.0:
            self.alive = False

    def repair(self, amount: float) -> None:
        self.alive = True
        self.hp = min(self.max_hp, self.hp + amount)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        px = -math.sin(self.angle)
        py = math.cos(self.angle)
        nx = math.cos(self.angle)
        ny = math.sin(self.angle)
        half_len = 20.0
        thick = 9.0
        corners = [
            (int(sx - px * half_len - nx * thick), int(sy - py * half_len - ny * thick)),
            (int(sx + px * half_len - nx * thick), int(sy + py * half_len - ny * thick)),
            (int(sx + px * half_len + nx * thick), int(sy + py * half_len + ny * thick)),
            (int(sx - px * half_len + nx * thick), int(sy - py * half_len + ny * thick)),
        ]
        fill_col = (100, 116, 139) if self.tier >= 5 else (133, 88, 50)
        edge_col = (51, 65, 85) if self.tier >= 5 else (74, 46, 22)
        pygame.draw.polygon(surface, fill_col, corners)
        pygame.draw.polygon(surface, edge_col, corners, 2)

        if self.hp < self.max_hp:
            ratio = max(0.0, self.hp / max(1.0, self.max_hp))
            pygame.draw.rect(surface, (15, 23, 19), (sx - 16, sy - 20, 32, 5))
            pygame.draw.rect(surface, (56, 189, 248), (sx - 16, sy - 20, int(32 * ratio), 5))


class ArrowTower:
    """Automated perimeter turret firing arrows at incoming enemies."""

    def __init__(self, angle: float, radius: float, level: int) -> None:
        self.angle = angle
        self.radius = radius
        self.level = level
        self.max_hp: float = 220.0 + (level - 1) * 70.0
        self.hp: float = self.max_hp
        self.cooldown_timer: float = 0.0
        self.alive: bool = True

    @property
    def x(self) -> float:
        return CAMP_CENTER_X + math.cos(self.angle) * self.radius

    @property
    def y(self) -> float:
        return CAMP_CENTER_Y + math.sin(self.angle) * self.radius

    def reposition(self, radius: float) -> None:
        self.radius = radius

    def take_damage(self, amount: float) -> None:
        if not self.alive:
            return
        self.hp = max(0.0, self.hp - amount)
        if self.hp <= 0.0:
            self.alive = False

    def repair(self, amount: float) -> None:
        self.alive = True
        self.hp = min(self.max_hp, self.hp + amount)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        pygame.draw.circle(surface, (71, 85, 105), (sx, sy), 20)
        pygame.draw.circle(surface, (245, 158, 11), (sx, sy), 20, 3)
        core_col = (253, 224, 71) if self.level >= 6 else (251, 146, 60)
        pygame.draw.circle(surface, core_col, (sx, sy), 8)
        if self.hp < self.max_hp:
            ratio = max(0.0, self.hp / max(1.0, self.max_hp))
            pygame.draw.rect(surface, (15, 23, 19), (sx - 18, sy - 28, 36, 5))
            pygame.draw.rect(surface, (245, 158, 11), (sx - 18, sy - 28, int(36 * ratio), 5))
