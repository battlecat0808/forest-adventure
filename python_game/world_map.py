"""Circular 10-ring WorldMap terrain, locked boundary stakes, soft biome patches, and Day/Night lighting."""

import math
import random
from typing import List, Optional, Sequence, Tuple

import pygame

from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    DAY_DURATION_SEC,
    DUSK_DURATION_SEC,
    FULL_CYCLE_SEC,
    RING_BANDS,
    WORLD_HEIGHT,
    WORLD_RADIUS,
    WORLD_WIDTH,
    clamp_circular_position,
    get_radial_mask,
    get_ring_at_point,
    get_unlocked_max_radius,
)


def _blend_rgb(
    base: Tuple[int, int, int],
    overlay: Tuple[int, int, int],
    alpha: float,
) -> Tuple[int, int, int]:
    return (
        int(base[0] * (1.0 - alpha) + overlay[0] * alpha),
        int(base[1] * (1.0 - alpha) + overlay[1] * alpha),
        int(base[2] * (1.0 - alpha) + overlay[2] * alpha),
    )


class DayNightCycle:
    """Tracks continuous Day -> Dusk -> Night progression and night wave counter."""

    def __init__(self) -> None:
        self.cycle_time: float = 0.0
        self.day_number: int = 1
        self.night_wave: int = 0
        self.phase: str = "DAY"

    def step(self, dt: float) -> Tuple[bool, bool]:
        prev_phase = self.phase
        self.cycle_time += dt
        entered_dawn = False

        while self.cycle_time >= FULL_CYCLE_SEC:
            self.cycle_time -= FULL_CYCLE_SEC
            self.day_number += 1
            entered_dawn = True

        if self.cycle_time < DAY_DURATION_SEC:
            self.phase = "DAY"
        elif self.cycle_time < DAY_DURATION_SEC + DUSK_DURATION_SEC:
            self.phase = "DUSK"
        else:
            self.phase = "NIGHT"

        entered_night = prev_phase != "NIGHT" and self.phase == "NIGHT"
        if entered_night:
            self.night_wave += 1
        return entered_night, entered_dawn

    @property
    def darkness_alpha(self) -> float:
        if self.phase == "DAY":
            return 0.0
        if self.phase == "DUSK":
            t = (self.cycle_time - DAY_DURATION_SEC) / DUSK_DURATION_SEC
            return 0.42 * max(0.0, min(1.0, t))
        night_elapsed = self.cycle_time - (DAY_DURATION_SEC + DUSK_DURATION_SEC)
        night_total = FULL_CYCLE_SEC - (DAY_DURATION_SEC + DUSK_DURATION_SEC)
        if night_elapsed < 2.5:
            t = night_elapsed / 2.5
            return 0.42 + 0.30 * max(0.0, min(1.0, t))
        if night_elapsed > night_total - 4.0:
            fade = (night_total - night_elapsed) / 4.0
            return 0.72 * max(0.0, min(1.0, fade))
        return 0.72

    @property
    def dusk_warmth(self) -> float:
        """Return 0.0..1.0 sunset orange warmth factor during DUSK and early dawn."""
        if self.phase == "DUSK":
            t = (self.cycle_time - DAY_DURATION_SEC) / max(0.1, DUSK_DURATION_SEC)
            return math.sin(max(0.0, min(1.0, t)) * math.pi)
        if self.phase == "NIGHT":
            night_elapsed = self.cycle_time - (DAY_DURATION_SEC + DUSK_DURATION_SEC)
            night_total = FULL_CYCLE_SEC - (DAY_DURATION_SEC + DUSK_DURATION_SEC)
            if night_elapsed > night_total - 4.0:
                return 0.55 * (1.0 - (night_total - night_elapsed) / 4.0)
        return 0.0

    @property
    def phase_seconds_left(self) -> int:
        if self.phase == "DAY":
            return max(1, math.ceil(DAY_DURATION_SEC - self.cycle_time))
        if self.phase == "DUSK":
            return max(1, math.ceil(DAY_DURATION_SEC + DUSK_DURATION_SEC - self.cycle_time))
        return max(1, math.ceil(FULL_CYCLE_SEC - self.cycle_time))


class WorldMap:
    """Manages circular 10 concentric biome rings, unlock progression, and pre-baked terrain patches."""

    def __init__(self) -> None:
        self.camp_level: int = 1
        rng = random.Random(3307)
        self.patches: List[Tuple[int, int, int, Tuple[int, int, int]]] = []
        for _ in range(420):
            ang = rng.uniform(0.0, math.tau)
            r = 180.0 + math.sqrt(rng.random()) * (WORLD_RADIUS - 210.0)
            px = int(CAMP_CENTER_X + math.cos(ang) * r)
            py = int(CAMP_CENTER_Y + math.sin(ang) * r)
            band = get_ring_at_point(px, py)
            blended = _blend_rgb(band.ground_color, band.patch_color, 0.26)
            self.patches.append((px, py, rng.randint(18, 56), blended))
        self.terrain_cache: pygame.Surface | None = None
        self._night_surface: pygame.Surface | None = None
        self._upscaled_night: pygame.Surface | None = None

    def get_unlocked_max_radius(self) -> float:
        return get_unlocked_max_radius(self.camp_level)

    def sync_unlocks(self, camp_level: int) -> List[str]:
        if camp_level <= self.camp_level:
            return []
        prev_lvl = self.camp_level
        self.camp_level = camp_level
        unlocked = []
        for b in RING_BANDS:
            if prev_lvl < b.required_camp_level <= camp_level:
                unlocked.append(f"第 {b.ring} 環・{b.zh_name}")
        return unlocked

    def clamp_position(self, x: float, y: float, radius: float) -> Tuple[float, float]:
        return clamp_circular_position(x, y, radius, self.camp_level)

    def get_zone_name(self, x: float, y: float) -> str:
        band = get_ring_at_point(x, y)
        return f"第 {band.ring}/{len(RING_BANDS)} 環・{band.zh_name}"

    def _ensure_terrain_cache(self) -> None:
        if self.terrain_cache is not None:
            return
        surf = pygame.Surface((WORLD_WIDTH, WORLD_HEIGHT))
        surf.fill((9, 17, 13))
        for b in reversed(RING_BANDS):
            pygame.draw.circle(surf, b.ground_color, (CAMP_CENTER_X, CAMP_CENTER_Y), int(b.max_radius))
            ring_border = _blend_rgb(b.ground_color, (15, 25, 19), 0.35)
            pygame.draw.circle(surf, ring_border, (CAMP_CENTER_X, CAMP_CENTER_Y), int(b.max_radius), 4)

        for px, py, rad, col in self.patches:
            pygame.draw.circle(surf, col, (px, py), rad)

        # Outer cliff rim
        pygame.draw.circle(surf, (7, 14, 11), (CAMP_CENTER_X, CAMP_CENTER_Y), WORLD_RADIUS + 14, 28)
        if hasattr(surf, "convert"):
            try:
                surf = surf.convert()
            except Exception:
                pass
        self.terrain_cache = surf

    def draw(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        view_w: int,
        view_h: int,
    ) -> None:
        self._ensure_terrain_cache()
        if self.terrain_cache is not None:
            src_rect = pygame.Rect(int(cam_x), int(cam_y), view_w, view_h)
            surface.blit(self.terrain_cache, (0, 0), area=src_rect)

        # Draw dashed amber barrier & wooden stakes around the first locked outer ring
        next_locked = next((b for b in RING_BANDS if self.camp_level < b.required_camp_level), None)
        if next_locked is not None:
            gate_r = float(next_locked.min_radius)
            cx = CAMP_CENTER_X - cam_x
            cy = CAMP_CENTER_Y - cam_y
            # Dashed amber ring segments
            seg_count = max(36, int((math.tau * gate_r) / 36.0))
            for i in range(seg_count):
                a0 = (i / seg_count) * math.tau
                a1 = ((i + 0.55) / seg_count) * math.tau
                x0 = cx + math.cos(a0) * gate_r
                y0 = cy + math.sin(a0) * gate_r
                x1 = cx + math.cos(a1) * gate_r
                y1 = cy + math.sin(a1) * gate_r
                if max(x0, x1) < -20 or min(x0, x1) > view_w + 20 or max(y0, y1) < -20 or min(y0, y1) > view_h + 20:
                    continue
                pygame.draw.line(surface, (245, 158, 11), (int(x0), int(y0)), (int(x1), int(y1)), 4)

            # Wooden boundary stakes
            stakes = max(24, int((math.tau * gate_r) / 72.0))
            for i in range(stakes):
                ang = (i / stakes) * math.tau
                px = int(cx + math.cos(ang) * gate_r)
                py = int(cy + math.sin(ang) * gate_r)
                if px < -24 or px > view_w + 24 or py < -24 or py > view_h + 24:
                    continue
                pygame.draw.circle(surface, (110, 68, 34), (px, py), 8)
                pygame.draw.circle(surface, (61, 36, 16), (px, py), 8, 2)

    def draw_night_overlay(
        self,
        surface: pygame.Surface,
        darkness_alpha: float,
        vision_sources: Sequence[Tuple[float, float, float, Optional[float]]] = (),
        cam_x: float = 0.0,
        cam_y: float = 0.0,
        phase: str = "NIGHT",
        dusk_warmth: float = 0.0,
        elapsed: float = 0.0,
        warm_lights: Sequence[Tuple[float, float, float]] = (),
    ) -> None:
        if darkness_alpha <= 0.01 and dusk_warmth <= 0.01:
            return
        view_w, view_h = surface.get_size()
        scale = 0.25
        w = max(1, int(view_w * scale))
        h = max(1, int(view_h * scale))
        if self._night_surface is None or self._night_surface.get_size() != (w, h):
            self._night_surface = pygame.Surface((w, h), pygame.SRCALPHA)
        if self._upscaled_night is None or self._upscaled_night.get_size() != (view_w, view_h):
            self._upscaled_night = pygame.Surface((view_w, view_h), pygame.SRCALPHA)

        alpha_byte = int(max(0, min(195, darkness_alpha * 255)))
        if phase == "DUSK" or dusk_warmth > 0.2:
            # Blend midnight indigo with sunset orange-amber during Dusk
            tint = _blend_rgb((6, 12, 30), (96, 38, 12), min(0.85, dusk_warmth))
        else:
            tint = (6, 12, 30)
        self._night_surface.fill((tint[0], tint[1], tint[2], alpha_byte))

        for wx, wy, rad, _ in vision_sources:
            sx = int(round((wx - cam_x) * scale))
            sy = int(round((wy - cam_y) * scale))
            sr = max(4, int(round((rad * scale) / 4.0) * 4))
            if sx + sr < 0 or sx - sr > w or sy + sr < 0 or sy - sr > h:
                continue
            brush = get_radial_mask(sr, center_alpha=0, edge_alpha=alpha_byte)
            self._night_surface.blit(brush, (sx - sr, sy - sr), special_flags=pygame.BLEND_RGBA_MIN)

        try:
            pygame.transform.smoothscale(self._night_surface, (view_w, view_h), self._upscaled_night)
            surface.blit(self._upscaled_night, (0, 0))
        except TypeError:
            upscaled = pygame.transform.smoothscale(self._night_surface, (view_w, view_h))
            surface.blit(upscaled, (0, 0))

        # Single soft radial warm glow centered on the Camp Furnace (no overlapping hard circles)
        glow_strength = max(darkness_alpha, dusk_warmth * 0.7)
        if glow_strength > 0.05 and warm_lights:
            lx, ly, lrad = warm_lights[0]
            flicker = 1.0 + math.sin(elapsed * 6.0) * 0.03
            sx = int(lx - cam_x)
            sy = int(ly - cam_y)
            r_eff = max(16, int(lrad * flicker))
            if not (sx + r_eff < 0 or sx - r_eff > view_w or sy + r_eff < 0 or sy - r_eff > view_h):
                glow_surf = self._get_soft_warm_glow(r_eff, int(min(54, 48 * glow_strength)))
                surface.blit(glow_surf, (sx - r_eff, sy - r_eff))

    def _get_soft_warm_glow(self, radius: int, max_alpha: int) -> pygame.Surface:
        """Return a cached smooth radial warm campfire glow with zero hard ring edges."""
        q_r = max(16, (radius // 8) * 8)
        q_a = max(4, (max_alpha // 4) * 4)
        cache = getattr(self, "_warm_glow_cache", None)
        if cache is None:
            cache = {}
            self._warm_glow_cache = cache
        key = (q_r, q_a)
        if key in cache:
            return cache[key]
        surf = pygame.Surface((q_r * 2, q_r * 2), pygame.SRCALPHA)
        steps = 20
        for i in range(steps, 0, -1):
            t = i / steps
            rad = max(1, int(q_r * t))
            # Smooth quadratic falloff: bright center, invisible at outer edge
            a = int(q_a * ((1.0 - t) ** 1.6) * 0.32)
            if a > 0:
                pygame.draw.circle(surf, (255, 178, 72, a), (q_r, q_r), rad)
        if len(cache) > 24:
            cache.clear()
        cache[key] = surf
        return surf
