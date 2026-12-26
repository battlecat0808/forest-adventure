"""Dual-layer Fog of War system (smooth explored memory mask + merged radial live vision pools)."""

import math
from typing import List, Optional, Sequence, Tuple, Union

import pygame

from .settings import CAMP_CENTER_X, CAMP_CENTER_Y, WORLD_WIDTH, get_radial_mask

FOG_CELL_SIZE: int = 80
FOG_GRID_DIM: int = math.ceil(WORLD_WIDTH / FOG_CELL_SIZE)  # 68 x 68 for 5400x5400 world
EXPLORED_MASK_SCALE: int = 16
EXPLORED_MASK_DIM: int = math.ceil(WORLD_WIDTH / EXPLORED_MASK_SCALE)  # 338 x 338

VisionSource = Union[
    Tuple[float, float, float],
    Tuple[float, float, float, Optional[float]],
]


class FogOfWar:
    """Tracks explored map memory and renders smooth radial fog masks without overlapping circle seams."""

    def __init__(self) -> None:
        self.explored: bytearray = bytearray(FOG_GRID_DIM * FOG_GRID_DIM)
        self.live_circles: List[Tuple[float, float, float, Optional[float]]] = []
        self._fog_surface: pygame.Surface | None = None
        self._upscaled_fog: pygame.Surface | None = None
        self._helper_mask: pygame.Surface | None = None
        self._clip_mask: pygame.Surface | None = None
        self._explored_mask: pygame.Surface | None = None
        self._stamped_keys: set = set()
        self.reveal_circle(float(CAMP_CENTER_X), float(CAMP_CENTER_Y), 420.0)

    def _ensure_explored_mask(self) -> Optional[pygame.Surface]:
        if not isinstance(getattr(pygame, "Surface", None), type):
            return None
        if self._explored_mask is None:
            self._explored_mask = pygame.Surface((EXPLORED_MASK_DIM, EXPLORED_MASK_DIM), pygame.SRCALPHA)
            self._explored_mask.fill((7, 13, 10, 245))
        return self._explored_mask

    def reset(self) -> None:
        self.explored = bytearray(FOG_GRID_DIM * FOG_GRID_DIM)
        self.live_circles = []
        self._explored_mask = None
        self._stamped_keys.clear()
        self.reveal_circle(float(CAMP_CENTER_X), float(CAMP_CENTER_Y), 420.0)

    def export_explored_indices(self) -> List[int]:
        return [i for i, val in enumerate(self.explored) if val == 1]

    def import_explored_indices(
        self,
        indices: Sequence[int] | None,
        source_grid_dim: Optional[int] = None,
        source_center: Optional[Tuple[float, float]] = None,
    ) -> None:
        if not indices:
            return
        src_dim = int(source_grid_dim) if source_grid_dim and int(source_grid_dim) > 0 else FOG_GRID_DIM
        if source_center is not None:
            shift_x = float(CAMP_CENTER_X) - float(source_center[0])
            shift_y = float(CAMP_CENTER_Y) - float(source_center[1])
        elif src_dim != FOG_GRID_DIM:
            old_center = (src_dim * FOG_CELL_SIZE) * 0.5
            shift_x = float(CAMP_CENTER_X) - old_center
            shift_y = float(CAMP_CENTER_Y) - old_center
        else:
            shift_x = 0.0
            shift_y = 0.0

        src_total = src_dim * src_dim
        mask_surf = self._ensure_explored_mask()
        rad_px = max(3, int(round((FOG_CELL_SIZE * 0.72) / EXPLORED_MASK_SCALE)))
        brush = get_radial_mask(rad_px, center_alpha=136, edge_alpha=245) if mask_surf is not None else None

        for raw_idx in indices:
            if not isinstance(raw_idx, int) or raw_idx < 0 or raw_idx >= src_total:
                continue
            if src_dim == FOG_GRID_DIM and shift_x == 0.0 and shift_y == 0.0:
                new_r = raw_idx // FOG_GRID_DIM
                new_c = raw_idx % FOG_GRID_DIM
            else:
                old_r = raw_idx // src_dim
                old_c = raw_idx % src_dim
                wx = (old_c + 0.5) * FOG_CELL_SIZE + shift_x
                wy = (old_r + 0.5) * FOG_CELL_SIZE + shift_y
                new_c = int(wx // FOG_CELL_SIZE)
                new_r = int(wy // FOG_CELL_SIZE)
                if not (0 <= new_r < FOG_GRID_DIM and 0 <= new_c < FOG_GRID_DIM):
                    continue
            self.explored[new_r * FOG_GRID_DIM + new_c] = 1
            if mask_surf is not None and brush is not None:
                c_wx = (new_c + 0.5) * FOG_CELL_SIZE
                c_wy = (new_r + 0.5) * FOG_CELL_SIZE
                mx = int(round(c_wx / EXPLORED_MASK_SCALE)) - rad_px
                my = int(round(c_wy / EXPLORED_MASK_SCALE)) - rad_px
                mask_surf.blit(brush, (mx, my), special_flags=pygame.BLEND_RGBA_MIN)

    def update_vision_sources(self, sources: Sequence[VisionSource]) -> None:
        normalized: List[Tuple[float, float, float, Optional[float]]] = []
        for s in sources:
            if len(s) == 4:
                wx, wy, radius, max_r = s
            else:
                wx, wy, radius = s
                max_r = None
            normalized.append((wx, wy, radius, max_r))
            stamp_key = (int(wx) // 16, int(wy) // 16, int(radius) // 12, int(max_r) // 20 if max_r is not None else -1)
            if stamp_key not in self._stamped_keys:
                if len(self._stamped_keys) > 4096:
                    self._stamped_keys.clear()
                self._stamped_keys.add(stamp_key)
                self.reveal_circle(wx, wy, radius, max_r)
        self.live_circles = normalized

    def _stamp_explored_mask(
        self,
        wx: float,
        wy: float,
        radius: float,
        max_radius_from_camp: Optional[float] = None,
    ) -> None:
        mask_surf = self._ensure_explored_mask()
        if mask_surf is None:
            return
        eff_r = radius
        if max_radius_from_camp is not None:
            dist_camp = math.hypot(wx - CAMP_CENTER_X, wy - CAMP_CENTER_Y)
            eff_r = min(radius, max(0.0, max_radius_from_camp - dist_camp + 10.0))
        rad_px = max(3, int(round(eff_r / EXPLORED_MASK_SCALE)))
        brush = get_radial_mask(rad_px, center_alpha=136, edge_alpha=245)
        mx = int(round(wx / EXPLORED_MASK_SCALE)) - rad_px
        my = int(round(wy / EXPLORED_MASK_SCALE)) - rad_px
        mask_surf.blit(brush, (mx, my), special_flags=pygame.BLEND_RGBA_MIN)

    def reveal_circle(
        self,
        wx: float,
        wy: float,
        radius: float,
        max_radius_from_camp: Optional[float] = None,
    ) -> None:
        min_c = max(0, int((wx - radius) // FOG_CELL_SIZE))
        max_c = min(FOG_GRID_DIM - 1, int((wx + radius) // FOG_CELL_SIZE))
        min_r = max(0, int((wy - radius) // FOG_CELL_SIZE))
        max_r = min(FOG_GRID_DIM - 1, int((wy + radius) // FOG_CELL_SIZE))
        r_sq = (radius + FOG_CELL_SIZE * 0.5) ** 2

        for r in range(min_r, max_r + 1):
            cy = (r + 0.5) * FOG_CELL_SIZE
            for c in range(min_c, max_c + 1):
                cx = (c + 0.5) * FOG_CELL_SIZE
                if max_radius_from_camp is not None:
                    if math.hypot(cx - CAMP_CENTER_X, cy - CAMP_CENTER_Y) > max_radius_from_camp:
                        continue
                dx = cx - wx
                dy = cy - wy
                if dx * dx + dy * dy <= r_sq:
                    self.explored[r * FOG_GRID_DIM + c] = 1

        self._stamp_explored_mask(wx, wy, radius, max_radius_from_camp)

    def is_point_visible(self, wx: float, wy: float) -> bool:
        dist_from_camp = math.hypot(wx - CAMP_CENTER_X, wy - CAMP_CENTER_Y)
        for cx, cy, rad, max_r in self.live_circles:
            if max_r is not None and dist_from_camp > max_r:
                continue
            dx = wx - cx
            dy = wy - cy
            if dx * dx + dy * dy <= rad * rad:
                return True
        return False

    def is_point_explored(self, wx: float, wy: float) -> bool:
        if self.is_point_visible(wx, wy):
            return True
        c = max(0, min(FOG_GRID_DIM - 1, int(wx // FOG_CELL_SIZE)))
        r = max(0, min(FOG_GRID_DIM - 1, int(wy // FOG_CELL_SIZE)))
        return self.explored[r * FOG_GRID_DIM + c] == 1

    def draw_overlay(
        self,
        surface: pygame.Surface,
        cam_x: float,
        cam_y: float,
        view_w: int,
        view_h: int,
    ) -> None:
        scale = 0.25
        w = max(1, int(view_w * scale))
        h = max(1, int(view_h * scale))

        if self._fog_surface is None or self._fog_surface.get_size() != (w, h):
            self._fog_surface = pygame.Surface((w, h), pygame.SRCALPHA)
            self._helper_mask = pygame.Surface((w, h), pygame.SRCALPHA)
            self._clip_mask = pygame.Surface((w, h), pygame.SRCALPHA)
        if self._upscaled_fog is None or self._upscaled_fog.get_size() != (view_w, view_h):
            self._upscaled_fog = pygame.Surface((view_w, view_h), pygame.SRCALPHA)

        self._fog_surface.fill((7, 13, 10, 245))

        # 1. Blit smooth explored memory slice (zero blocky 80px grid edges & sub-cell camera alignment)
        explored_mask = self._ensure_explored_mask()
        if explored_mask is not None:
            sx0 = max(0, int(math.floor(cam_x / EXPLORED_MASK_SCALE)))
            sy0 = max(0, int(math.floor(cam_y / EXPLORED_MASK_SCALE)))
            sx1 = min(EXPLORED_MASK_DIM, int(math.ceil((cam_x + view_w) / EXPLORED_MASK_SCALE)) + 1)
            sy1 = min(EXPLORED_MASK_DIM, int(math.ceil((cam_y + view_h) / EXPLORED_MASK_SCALE)) + 1)
            sw = sx1 - sx0
            sh = sy1 - sy0
            if sw > 0 and sh > 0:
                crop = explored_mask.subsurface(pygame.Rect(sx0, sy0, sw, sh))
                dest_w = max(1, int(round(sw * EXPLORED_MASK_SCALE * scale)))
                dest_h = max(1, int(round(sh * EXPLORED_MASK_SCALE * scale)))
                scaled = pygame.transform.smoothscale(crop, (dest_w, dest_h))
                blit_x = int(round((sx0 * EXPLORED_MASK_SCALE - cam_x) * scale))
                blit_y = int(round((sy0 * EXPLORED_MASK_SCALE - cam_y) * scale))
                self._fog_surface.blit(scaled, (blit_x, blit_y), special_flags=pygame.BLEND_RGBA_MIN)

        # 2. Merge radial live vision pools seamlessly via BLEND_RGBA_MIN
        bounded_circles = []
        for wx, wy, rad, max_r in self.live_circles:
            sx = int(round((wx - cam_x) * scale))
            sy = int(round((wy - cam_y) * scale))
            sr = max(4, int(round((rad * scale) / 4.0) * 4))
            if sx + sr < 0 or sx - sr > w or sy + sr < 0 or sy - sr > h:
                continue
            if max_r is not None:
                bounded_circles.append((sx, sy, sr, max_r))
                continue
            brush = get_radial_mask(sr, center_alpha=0, edge_alpha=255)
            self._fog_surface.blit(brush, (sx - sr, sy - sr), special_flags=pygame.BLEND_RGBA_MIN)

        # 3. Clip bounded helper vision strictly inside unlocked max_r ring
        if bounded_circles and self._helper_mask is not None and self._clip_mask is not None:
            self._helper_mask.fill((255, 255, 255, 255))
            ring_r = bounded_circles[0][3]
            for sx, sy, sr, max_r in bounded_circles:
                ring_r = max_r
                brush = get_radial_mask(sr, center_alpha=0, edge_alpha=255)
                self._helper_mask.blit(brush, (sx - sr, sy - sr), special_flags=pygame.BLEND_RGBA_MIN)

            camp_sx = int(round((CAMP_CENTER_X - cam_x) * scale))
            camp_sy = int(round((CAMP_CENTER_Y - cam_y) * scale))
            clip_r = max(1, int(round(ring_r * scale)))
            self._clip_mask.fill((0, 0, 0, 255))
            pygame.draw.circle(self._clip_mask, (0, 0, 0, 0), (camp_sx, camp_sy), clip_r)
            self._helper_mask.blit(self._clip_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MAX)
            self._fog_surface.blit(self._helper_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

        try:
            pygame.transform.smoothscale(self._fog_surface, (view_w, view_h), self._upscaled_fog)
            surface.blit(self._upscaled_fog, (0, 0))
        except TypeError:
            upscaled = pygame.transform.smoothscale(self._fog_surface, (view_w, view_h))
            surface.blit(upscaled, (0, 0))
