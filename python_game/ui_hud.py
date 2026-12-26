"""Pygame HUDRenderer: Resolution-Scaled Minecraft-inspired HUD, 4-Difficulty Title, Interactive Tutorial & Modals."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from .camp import Camp
from .fog import FogOfWar
from .player import Player
from .resource import AnimalEntity, TreeNode
from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    CHEST_RARITIES,
    C_CYAN_DASH,
    C_GOLD,
    C_GREEN_HP,
    C_RED_HP,
    C_SKY_DAY,
    C_SKY_NIGHT,
    C_TEXT_MUTED,
    C_WHITE,
    DAY_DURATION_SEC,
    DIFFICULTY_LEVELS,
    DIFFICULTY_ORDER,
    DUSK_DURATION_SEC,
    HERO_CLASSES,
    HERO_CLASS_ORDER,
    MAX_UPGRADE_LEVEL,
    NIGHT_DURATION_SEC,
    RING_BANDS,
    WORLD_RADIUS,
    can_upgrade_facility,
    get_max_lumberjacks,
    get_unlocked_mercenary_slots,
    get_upgrade_config,
    load_facility_icon,
    load_ui_font,
)
from .world_map import DayNightCycle

# Minecraft-inspired stone palette
MC_STONE_BG = (38, 41, 46)
MC_STONE_DARK = (20, 22, 26)
MC_STONE_LIGHT = (118, 124, 134)
MC_SLOT_BG = (48, 52, 58)
MC_SLOT_SHADOW = (24, 26, 30)
MC_SLOT_HILITE = (128, 134, 144)


class HUDRenderer:
    """Renders Title selector, crisp resolution-scaled Minecraft-style HUD, Tutorial, Radar & Modals."""

    def __init__(self) -> None:
        self._ui_scale: float = 0.0
        self._panel_cache: Dict[tuple, pygame.Surface] = {}
        self._text_cache: Dict[tuple, Tuple[pygame.Surface, pygame.Surface]] = {}
        self._portrait_cache: Dict[tuple, pygame.Surface] = {}
        self.world_font = load_ui_font(16, bold=True)
        self.world_small_font = load_ui_font(13, bold=True)
        self.logo_font = load_ui_font(54, bold=True)
        self.title_font = load_ui_font(40, bold=True)
        self.heading_font = load_ui_font(22, bold=True)
        self.font = load_ui_font(16, bold=True)
        self.small_font = load_ui_font(13, bold=True)
        self.micro_font = load_ui_font(11, bold=True)
        self._sync_scale(1280, 720)

        self.main_menu_rects: Dict[str, pygame.Rect] = {}
        self.setup_back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.settings_rects: Dict[str, pygame.Rect] = {}
        self.mode_rects: Dict[str, pygame.Rect] = {}
        self.class_rects: Dict[str, pygame.Rect] = {}
        self.class_rects_p2: Dict[str, pygame.Rect] = {}
        self.difficulty_rects: Dict[str, pygame.Rect] = {}
        self.start_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.load_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_btn_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_box_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_close_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.modal_buttons: Dict[str, pygame.Rect] = {}

    def _sync_scale(self, sw: int, sh: int) -> float:
        """Compute native UI scale relative to 1280x720 and reload crisp cached fonts when changed."""
        scale = round(max(0.82, min(2.4, min(sw / 1280.0, sh / 720.0))), 2)
        if abs(scale - self._ui_scale) > 0.005:
            self._ui_scale = scale
            self._panel_cache.clear()
            self._text_cache.clear()
            self._portrait_cache.clear()
            self.logo_font = load_ui_font(max(26, int(round(54 * scale))), bold=True)
            self.title_font = load_ui_font(max(20, int(round(40 * scale))), bold=True)
            self.heading_font = load_ui_font(max(14, int(round(22 * scale))), bold=True)
            self.font = load_ui_font(max(11, int(round(16 * scale))), bold=True)
            self.small_font = load_ui_font(max(10, int(round(13 * scale))), bold=True)
            self.micro_font = load_ui_font(max(9, int(round(11 * scale))), bold=True)
        return self._ui_scale

    def _s(self, v: float) -> int:
        return int(round(v * self._ui_scale))

    def _p(self, v: float) -> int:
        return max(1, int(round(v * self._ui_scale)))

    def _get_alpha_rect(self, w: int, h: int, color: Tuple[int, int, int], alpha: int) -> pygame.Surface:
        key = (w, h, color[0], color[1], color[2], alpha)
        surf = self._panel_cache.get(key)
        if surf is None:
            if len(self._panel_cache) > 96:
                self._panel_cache.clear()
            surf = pygame.Surface((max(1, w), max(1, h)), pygame.SRCALPHA)
            surf.fill((color[0], color[1], color[2], alpha))
            self._panel_cache[key] = surf
        return surf

    def _draw_mc_panel(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        bg_color: Tuple[int, int, int] = MC_STONE_BG,
        alpha: int = 228,
        border_color: Tuple[int, int, int] = MC_STONE_LIGHT,
        dark_edge: Tuple[int, int, int] = MC_STONE_DARK,
    ) -> None:
        """Draw a Minecraft-style crisp beveled stone frame scaled to current resolution."""
        panel = self._get_alpha_rect(rect.width, rect.height, bg_color, alpha)
        surface.blit(panel, (rect.x, rect.y))
        bw = self._p(2)
        pygame.draw.rect(surface, (10, 12, 14), rect, bw)
        pygame.draw.line(surface, border_color, (rect.x + bw, rect.y + bw), (rect.right - bw - 1, rect.y + bw), bw)
        pygame.draw.line(surface, border_color, (rect.x + bw, rect.y + bw), (rect.x + bw, rect.bottom - bw - 1), bw)
        pygame.draw.line(surface, dark_edge, (rect.x + bw, rect.bottom - bw - 1), (rect.right - bw - 1, rect.bottom - bw - 1), bw)
        pygame.draw.line(surface, dark_edge, (rect.right - bw - 1, rect.y + bw), (rect.right - bw - 1, rect.bottom - bw - 1), bw)

    def _draw_emerald_modal_frame(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        header_h: int,
        border_color: Tuple[int, int, int] = (96, 124, 108),
        accent_color: Tuple[int, int, int] = C_GOLD,
        header_bg: Tuple[int, int, int] = (26, 40, 34),
        divider_color: Tuple[int, int, int] = (58, 82, 68),
        accent_thickness: int = 3,
    ) -> None:
        """Draw the unified Deep-Emerald Slate rounded modal container with header band, accent strip & divider."""
        s = self._s
        p = self._p
        pygame.draw.rect(surface, (20, 29, 25), rect, border_radius=12)
        pygame.draw.rect(surface, border_color, rect, p(2), border_radius=12)
        hdr_band = pygame.Rect(rect.x + p(2), rect.y + p(2), rect.width - p(4), header_h)
        pygame.draw.rect(surface, header_bg, hdr_band, border_top_left_radius=10, border_top_right_radius=10)
        pygame.draw.rect(
            surface,
            accent_color,
            (rect.x + s(24), rect.y + p(2), rect.width - s(48), p(accent_thickness)),
            border_radius=2,
        )
        div_y = rect.y + header_h + p(2)
        pygame.draw.line(surface, divider_color, (rect.x + s(20), div_y), (rect.right - s(20), div_y), p(1))

    def _draw_pill_badge(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        text: str,
        text_color: Tuple[int, int, int],
        bg_color: Tuple[int, int, int] = (16, 23, 20),
        border_color: Tuple[int, int, int] = (48, 66, 58),
        radius: int = 5,
        font=None,
    ) -> None:
        """Draw a rounded pill badge with dynamically centered shadow text across all UI scales."""
        f = font if font is not None else self.micro_font
        pygame.draw.rect(surface, bg_color, rect, border_radius=radius)
        pygame.draw.rect(surface, border_color, rect, self._p(1), border_radius=radius)
        lbl, _ = self._get_cached_text(f, text, text_color)
        ty = rect.y + (rect.height - lbl.get_height()) // 2
        self._draw_shadow_text(surface, f, text, rect.centerx, ty, text_color, center=True)

    def _draw_mc_slot(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        highlight_color: Optional[Tuple[int, int, int]] = None,
    ) -> None:
        """Draw a recessed Minecraft inventory/hotbar slot."""
        slot_surf = self._get_alpha_rect(rect.width, rect.height, MC_SLOT_BG, 215)
        surface.blit(slot_surf, (rect.x, rect.y))
        bw = self._p(2)
        pygame.draw.line(surface, MC_SLOT_SHADOW, (rect.x, rect.y), (rect.right - 1, rect.y), bw)
        pygame.draw.line(surface, MC_SLOT_SHADOW, (rect.x, rect.y), (rect.x, rect.bottom - 1), bw)
        pygame.draw.line(surface, MC_SLOT_HILITE, (rect.x, rect.bottom - 1), (rect.right - 1, rect.bottom - 1), bw)
        pygame.draw.line(surface, MC_SLOT_HILITE, (rect.right - 1, rect.y), (rect.right - 1, rect.bottom - 1), bw)
        if highlight_color is not None:
            pygame.draw.rect(surface, highlight_color, rect, bw)

    def _get_cached_text(
        self,
        font,
        text: str,
        color: Tuple[int, int, int],
    ) -> Tuple[pygame.Surface, pygame.Surface]:
        key = (id(font), text, color)
        cached = self._text_cache.get(key)
        if cached is None:
            if len(self._text_cache) > 384:
                self._text_cache.clear()
            cached = (font.render(text, True, color), font.render(text, True, (10, 12, 14)))
            self._text_cache[key] = cached
        return cached

    def _draw_mc_button(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        bg: Tuple[int, int, int],
        hover_bg: Tuple[int, int, int],
        border: Tuple[int, int, int],
        text_color: Tuple[int, int, int],
        mouse_pos: Tuple[int, int],
        font=None,
    ) -> None:
        hovered = rect.collidepoint(mouse_pos)
        fill = hover_bg if hovered else bg
        self._draw_mc_panel(surface, rect, fill, 242, C_GOLD if hovered else border, (18, 20, 22))
        f = font if font is not None else self.font
        sh_off = self._p(1)
        lbl, shadow = self._get_cached_text(f, label, text_color)
        tx = rect.centerx - lbl.get_width() // 2
        ty = rect.y + (rect.height - lbl.get_height()) // 2
        surface.blit(shadow, (tx + sh_off, ty + sh_off))
        surface.blit(lbl, (tx, ty))

    def _draw_shadow_text(
        self,
        surface: pygame.Surface,
        font,
        text: str,
        x: int,
        y: int,
        color: Tuple[int, int, int],
        center: bool = False,
    ) -> None:
        lbl, sh = self._get_cached_text(font, text, color)
        sh_off = self._p(1)
        dx = x - lbl.get_width() // 2 if center else x
        surface.blit(sh, (dx + sh_off, y + sh_off))
        surface.blit(lbl, (dx, y))

    def _draw_mc_heart(self, surface: pygame.Surface, x: int, y: int, state: str, low_flash: bool = False) -> None:
        """Draw a crisp scaled blocky Minecraft-style heart icon."""
        s = self._s
        p = self._p
        outline = (255, 255, 255) if low_flash else (16, 16, 18)
        pygame.draw.rect(surface, outline, (x + s(2), y, p(4), p(2)))
        pygame.draw.rect(surface, outline, (x + s(8), y, p(4), p(2)))
        pygame.draw.rect(surface, outline, (x, y + s(2), p(14), p(5)))
        pygame.draw.rect(surface, outline, (x + s(2), y + s(7), p(10), p(3)))
        pygame.draw.rect(surface, outline, (x + s(4), y + s(10), p(6), p(2)))
        pygame.draw.rect(surface, outline, (x + s(6), y + s(12), p(2), p(2)))

        empty_col = (44, 34, 38)
        pygame.draw.rect(surface, empty_col, (x + s(2), y + s(2), p(4), p(5)))
        pygame.draw.rect(surface, empty_col, (x + s(8), y + s(2), p(4), p(5)))
        pygame.draw.rect(surface, empty_col, (x + s(4), y + s(4), p(6), p(5)))
        pygame.draw.rect(surface, empty_col, (x + s(5), y + s(9), p(4), p(2)))

        if state == "empty":
            return
        fill_col = (228, 42, 52)
        if state == "half":
            pygame.draw.rect(surface, fill_col, (x + s(2), y + s(2), p(5), p(5)))
            pygame.draw.rect(surface, fill_col, (x + s(4), y + s(7), p(3), p(2)))
            pygame.draw.rect(surface, fill_col, (x + s(6), y + s(9), p(1), p(2)))
        else:
            pygame.draw.rect(surface, fill_col, (x + s(2), y + s(2), p(4), p(5)))
            pygame.draw.rect(surface, fill_col, (x + s(8), y + s(2), p(4), p(5)))
            pygame.draw.rect(surface, fill_col, (x + s(4), y + s(4), p(6), p(5)))
            pygame.draw.rect(surface, fill_col, (x + s(5), y + s(9), p(4), p(2)))
        pygame.draw.rect(surface, (255, 190, 190), (x + s(3), y + s(3), p(2), p(2)))

    def _draw_mc_armor(self, surface: pygame.Surface, x: int, y: int, state: str) -> None:
        """Draw a crisp scaled blocky Minecraft-style armor icon."""
        s = self._s
        p = self._p
        pygame.draw.rect(surface, (16, 18, 22), (x + s(1), y, p(12), p(5)))
        pygame.draw.rect(surface, (16, 18, 22), (x + s(3), y + s(5), p(8), p(7)))
        pygame.draw.rect(surface, (46, 50, 56), (x + s(2), y + s(1), p(10), p(3)))
        pygame.draw.rect(surface, (46, 50, 56), (x + s(4), y + s(4), p(6), p(7)))
        if state == "empty":
            return
        col = (186, 212, 232)
        if state == "half":
            pygame.draw.rect(surface, col, (x + s(2), y + s(1), p(5), p(3)))
            pygame.draw.rect(surface, col, (x + s(4), y + s(4), p(3), p(7)))
        else:
            pygame.draw.rect(surface, col, (x + s(2), y + s(1), p(10), p(3)))
            pygame.draw.rect(surface, col, (x + s(4), y + s(4), p(6), p(7)))
        pygame.draw.rect(surface, (238, 246, 255), (x + s(3), y + s(2), p(2), p(2)))

    def _draw_mc_stamina(self, surface: pygame.Surface, x: int, y: int, state: str) -> None:
        """Draw a crisp scaled blocky cyan sprint/stamina icon."""
        s = self._s
        p = self._p
        pygame.draw.rect(surface, (14, 20, 26), (x + s(4), y, p(7), p(5)))
        pygame.draw.rect(surface, (14, 20, 26), (x + s(1), y + s(5), p(11), p(4)))
        pygame.draw.rect(surface, (14, 20, 26), (x + s(4), y + s(9), p(6), p(5)))
        pygame.draw.rect(surface, (30, 44, 52), (x + s(5), y + s(1), p(5), p(4)))
        pygame.draw.rect(surface, (30, 44, 52), (x + s(2), y + s(6), p(9), p(2)))
        pygame.draw.rect(surface, (30, 44, 52), (x + s(5), y + s(8), p(4), p(5)))
        if state == "empty":
            return
        col = C_CYAN_DASH
        if state == "half":
            pygame.draw.rect(surface, col, (x + s(5), y + s(1), p(5), p(4)))
            pygame.draw.rect(surface, col, (x + s(2), y + s(6), p(5), p(2)))
        else:
            pygame.draw.rect(surface, col, (x + s(5), y + s(1), p(5), p(4)))
            pygame.draw.rect(surface, col, (x + s(2), y + s(6), p(9), p(2)))
            pygame.draw.rect(surface, col, (x + s(5), y + s(8), p(4), p(5)))
        pygame.draw.rect(surface, (207, 250, 254), (x + s(6), y + s(2), p(2), p(2)))

    def _draw_segmented_bar(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        w: int,
        h: int,
        ratio: float,
        color: Tuple[int, int, int],
        segments: int = 10,
        ghost_ratio: Optional[float] = None,
    ) -> None:
        """Draw a Minecraft XP / Boss-bar style segmented meter."""
        clamped = max(0.0, min(1.0, ratio))
        pad = self._p(1)
        pygame.draw.rect(surface, (12, 14, 16), (x - pad, y - pad, w + pad * 2, h + pad * 2))
        pygame.draw.rect(surface, (26, 30, 34), (x, y, w, h))
        if ghost_ratio is not None:
            g_clamped = max(clamped, min(1.0, ghost_ratio))
            if g_clamped > clamped + 0.005:
                pygame.draw.rect(surface, (245, 158, 11), (x, y, max(2, int(w * g_clamped)), h))
        if clamped > 0.0:
            fw = max(2, int(w * clamped))
            pygame.draw.rect(surface, color, (x, y, fw, h))
            bright = (min(255, color[0] + 42), min(255, color[1] + 42), min(255, color[2] + 42))
            pygame.draw.rect(surface, bright, (x, y, fw, max(1, h // 3)))
        if segments > 1:
            sep_w = self._p(1)
            for i in range(1, segments):
                sx = x + int(w * (i / segments))
                pygame.draw.line(surface, (12, 14, 16), (sx, y), (sx, y + h - 1), sep_w)

    def _draw_mc_java_button(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        mouse_pos: Tuple[int, int],
        enabled: bool = True,
        accent: Optional[Tuple[int, int, int]] = None,
        font=None,
    ) -> None:
        """Draw a classic Minecraft Java Edition beveled gray stone button."""
        hovered = enabled and rect.collidepoint(mouse_pos)
        if not enabled:
            fill = (52, 54, 60)
            hi = (72, 75, 82)
            lo = (30, 32, 36)
            text_col = (132, 138, 146)
        elif accent is not None:
            fill = (
                min(255, accent[0] + (18 if hovered else 0)),
                min(255, accent[1] + (22 if hovered else 0)),
                min(255, accent[2] + (16 if hovered else 0)),
            )
            hi = (min(255, fill[0] + 55), min(255, fill[1] + 55), min(255, fill[2] + 55))
            lo = (max(0, fill[0] - 35), max(0, fill[1] - 35), max(0, fill[2] - 35))
            text_col = (255, 255, 168) if hovered else C_WHITE
        elif hovered:
            fill = (118, 136, 182)
            hi = (182, 198, 240)
            lo = (66, 78, 114)
            text_col = (255, 255, 160)
        else:
            fill = (108, 112, 118)
            hi = (168, 174, 182)
            lo = (56, 60, 66)
            text_col = C_WHITE

        panel = self._get_alpha_rect(rect.width, rect.height, fill, 240)
        surface.blit(panel, (rect.x, rect.y))
        # Subtle stone-strip sheen on upper half
        if enabled:
            sheen = self._get_alpha_rect(max(1, rect.width - 4), max(1, rect.height // 2 - 2), (255, 255, 255), 16)
            surface.blit(sheen, (rect.x + 2, rect.y + 2))
        bw = self._p(2)
        pygame.draw.rect(surface, (10, 12, 14), rect, bw)
        pygame.draw.line(surface, hi, (rect.x + bw, rect.y + bw), (rect.right - bw - 1, rect.y + bw), bw)
        pygame.draw.line(surface, hi, (rect.x + bw, rect.y + bw), (rect.x + bw, rect.bottom - bw - 1), bw)
        pygame.draw.line(surface, lo, (rect.x + bw, rect.bottom - bw - 1), (rect.right - bw - 1, rect.bottom - bw - 1), bw)
        pygame.draw.line(surface, lo, (rect.right - bw - 1, rect.y + bw), (rect.right - bw - 1, rect.bottom - bw - 1), bw)

        f = font if font is not None else self.font
        lbl, shadow = self._get_cached_text(f, label, text_col)
        sh_off = self._p(1)
        tx = rect.centerx - lbl.get_width() // 2
        ty = rect.y + (rect.height - lbl.get_height()) // 2
        surface.blit(shadow, (tx + sh_off, ty + sh_off))
        surface.blit(lbl, (tx, ty))

    def draw_title_overlay(
        self,
        surface: pygame.Surface,
        selected_class: str,
        has_saved: bool,
        mouse_pos: Tuple[int, int] = (0, 0),
        selected_difficulty: str = "normal",
        two_player_mode: bool = False,
        selected_class_p2: str = "mage",
        title_screen: str = "SETUP",
        muted: bool = False,
        is_fullscreen: bool = False,
        show_skill_preview: bool = False,
        elapsed: float = 0.0,
    ) -> None:
        sw, sh = surface.get_size()
        self._sync_scale(sw, sh)
        if title_screen == "MAIN":
            self._draw_title_main(surface, has_saved, mouse_pos, elapsed)
            return
        if title_screen == "SETTINGS":
            self.draw_settings_overlay(
                surface,
                muted=muted,
                is_fullscreen=is_fullscreen,
                difficulty=selected_difficulty,
                show_skill_preview=show_skill_preview,
                mouse_pos=mouse_pos,
            )
            return
        self._draw_title_setup(
            surface,
            selected_class,
            has_saved,
            mouse_pos,
            selected_difficulty,
            two_player_mode,
            selected_class_p2,
        )

    def _draw_title_main(
        self,
        surface: pygame.Surface,
        has_saved: bool,
        mouse_pos: Tuple[int, int],
        elapsed: float = 0.0,
    ) -> None:
        """Minecraft Java Edition inspired main landing screen showcasing the live forest world."""
        sw, sh = surface.get_size()
        s = self._s
        p = self._p

        # Light atmospheric dim so the forest & campfire shine through behind the menu
        overlay = self._get_alpha_rect(sw, sh, (8, 14, 11), 118)
        surface.blit(overlay, (0, 0))

        self.main_menu_rects.clear()
        self.mode_rects.clear()
        self.class_rects.clear()
        self.class_rects_p2.clear()
        self.difficulty_rects.clear()
        self.settings_rects.clear()
        self.start_rect = pygame.Rect(0, 0, 0, 0)
        self.setup_back_rect = pygame.Rect(0, 0, 0, 0)
        self.load_rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_btn_rect = pygame.Rect(0, 0, 0, 0)

        # 3D Blocky Extruded Logo "FOREST ADVENTURE"
        logo_y = max(s(56), sh // 2 - s(238))
        logo_txt = "FOREST ADVENTURE"
        logo_main, _ = self._get_cached_text(self.logo_font, logo_txt, (238, 240, 234))
        logo_depth, _ = self._get_cached_text(self.logo_font, logo_txt, (34, 38, 42))
        logo_mid, _ = self._get_cached_text(self.logo_font, logo_txt, (84, 90, 96))
        lx = sw // 2 - logo_main.get_width() // 2
        for d in range(p(6), p(2), -1):
            surface.blit(logo_depth, (lx + d // 2, logo_y + d))
        surface.blit(logo_mid, (lx + p(1), logo_y + p(2)))
        surface.blit(logo_main, (lx, logo_y))

        # Pulsing yellow Minecraft-style splash subtitle
        splash_bob = int(math.sin(elapsed * 4.2) * s(2))
        splash_y = logo_y + logo_main.get_height() + s(6) + splash_bob
        self._draw_shadow_text(
            surface,
            self.font,
            "10-RING SURVIVAL!",
            sw // 2,
            splash_y,
            (253, 224, 71),
            center=True,
        )

        # Classic centered vertical Minecraft Java Edition stone button column
        btn_w = s(400)
        btn_h = s(42)
        gap = s(12)
        bx = sw // 2 - btn_w // 2
        by = max(splash_y + s(48), sh // 2 - s(76))

        r_sp = pygame.Rect(bx, by, btn_w, btn_h)
        self.main_menu_rects["singleplayer"] = r_sp
        self._draw_mc_java_button(surface, r_sp, "單人遊戲", mouse_pos, font=self.font)

        r_mp = pygame.Rect(bx, by + (btn_h + gap), btn_w, btn_h)
        self.main_menu_rects["multiplayer"] = r_mp
        self._draw_mc_java_button(surface, r_mp, "雙人遊戲 (2P Co-op)", mouse_pos, font=self.font)

        r_load = pygame.Rect(bx, by + (btn_h + gap) * 2, btn_w, btn_h)
        self.main_menu_rects["load"] = r_load
        if has_saved:
            self.load_rect = r_load
        self._draw_mc_java_button(
            surface,
            r_load,
            "讀取存檔 [L]" if has_saved else "讀取存檔 (無存檔)",
            mouse_pos,
            enabled=has_saved,
            font=self.font,
        )

        r_tut = pygame.Rect(bx, by + (btn_h + gap) * 3, btn_w, btn_h)
        self.main_menu_rects["tutorial"] = r_tut
        self.tutorial_btn_rect = r_tut
        self._draw_mc_java_button(surface, r_tut, "遊戲教學 [H]", mouse_pos, font=self.font)

        # Bottom split row: Settings... | Quit Game
        row_y = by + (btn_h + gap) * 4 + s(10)
        half_w = (btn_w - gap) // 2
        r_set = pygame.Rect(bx, row_y, half_w, btn_h)
        r_quit = pygame.Rect(bx + half_w + gap, row_y, btn_w - half_w - gap, btn_h)
        self.main_menu_rects["settings"] = r_set
        self.main_menu_rects["quit"] = r_quit
        self._draw_mc_java_button(surface, r_set, "設定...", mouse_pos, font=self.font)
        self._draw_mc_java_button(surface, r_quit, "離開遊戲", mouse_pos, font=self.font)

        # Minimal corner footer strings (like Minecraft Java Edition)
        self._draw_shadow_text(surface, self.small_font, "Forest Adventure v2.0", s(14), sh - s(26), C_WHITE)
        r_hint = "F11 全螢幕  |  M 靜音  |  H 教學"
        r_w = self._get_cached_text(self.small_font, r_hint, C_TEXT_MUTED)[0].get_width()
        self._draw_shadow_text(surface, self.small_font, r_hint, sw - r_w - s(14), sh - s(26), C_TEXT_MUTED)

    def draw_settings_overlay(
        self,
        surface: pygame.Surface,
        muted: bool = False,
        is_fullscreen: bool = False,
        difficulty: str = "normal",
        show_skill_preview: bool = False,
        mouse_pos: Tuple[int, int] = (0, 0),
        in_game: bool = False,
    ) -> None:
        """Classic Minecraft-style vertical Options / Settings screen."""
        sw, sh = surface.get_size()
        self._sync_scale(sw, sh)
        s = self._s

        overlay = self._get_alpha_rect(sw, sh, (8, 12, 10), 205)
        surface.blit(overlay, (0, 0))

        self.settings_rects.clear()
        self.main_menu_rects.clear()
        self.mode_rects.clear()
        self.class_rects.clear()
        self.class_rects_p2.clear()
        self.difficulty_rects.clear()
        self.start_rect = pygame.Rect(0, 0, 0, 0)
        self.setup_back_rect = pygame.Rect(0, 0, 0, 0)
        self.load_rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_btn_rect = pygame.Rect(0, 0, 0, 0)

        top_y = max(s(86), sh // 2 - s(210))
        self._draw_shadow_text(surface, self.heading_font, "遊戲設定", sw // 2, top_y, C_WHITE, center=True)

        diff_cfg = DIFFICULTY_LEVELS.get(difficulty, DIFFICULTY_LEVELS["normal"])
        diff_prefix = "當前難度" if in_game else "預設難度"
        options = [
            ("mute", f"音效：{'靜音' if muted else '開啟'}"),
            ("fullscreen", f"顯示模式：{'原生全螢幕' if is_fullscreen else '視窗模式'}"),
            ("difficulty", f"{diff_prefix}：{diff_cfg.zh_name} ({diff_cfg.raider_mult:g}x)"),
            ("skill_preview", f"技能範圍常駐預覽：{'開啟' if show_skill_preview else '關閉 (簡潔)'}"),
        ]

        btn_w, btn_h, gap = s(440), s(44), s(14)
        bx = sw // 2 - btn_w // 2
        y0 = top_y + s(56)
        for idx, (opt_key, opt_lbl) in enumerate(options):
            rect = pygame.Rect(bx, y0 + idx * (btn_h + gap), btn_w, btn_h)
            self.settings_rects[opt_key] = rect
            self._draw_mc_java_button(surface, rect, opt_lbl, mouse_pos, font=self.font)

        done_rect = pygame.Rect(sw // 2 - s(130), y0 + len(options) * (btn_h + gap) + s(24), s(260), s(44))
        self.settings_rects["done"] = done_rect
        self._draw_mc_java_button(surface, done_rect, "完成 [Esc]", mouse_pos, accent=(58, 122, 66), font=self.font)

    def _draw_hero_portrait(
        self,
        surface: pygame.Surface,
        cls_key: str,
        cx: int,
        cy: int,
        r: int,
        accent: Tuple[int, int, int],
    ) -> None:
        """Blit a cached vector hero portrait medallion matching the in-game Player character art."""
        half = r + max(4, int(round(r * 0.15)))
        cache_key = (cls_key, r, accent)
        cached = self._portrait_cache.get(cache_key)
        if cached is None:
            if len(self._portrait_cache) >= 32:
                self._portrait_cache.clear()
            cached = pygame.Surface((half * 2 + 1, half * 2 + 1), pygame.SRCALPHA)
            self._render_hero_portrait(cached, cls_key, half, half, r, accent)
            self._portrait_cache[cache_key] = cached
        surface.blit(cached, (cx - half, cy - half))

    def _render_hero_portrait(
        self,
        surface: pygame.Surface,
        cls_key: str,
        cx: int,
        cy: int,
        r: int,
        accent: Tuple[int, int, int],
    ) -> None:
        """Render the detailed vector hero portrait medallion onto a target surface."""
        sc = r / 30.0
        def _k(v: float) -> int:
            return int(round(v * sc))
        def _kp(v: float) -> int:
            return max(1, int(round(v * sc)))

        # Deep circular medallion backing + subtle inner rim
        bg_col = (
            max(16, int(accent[0] * 0.24)),
            max(20, int(accent[1] * 0.24)),
            max(22, int(accent[2] * 0.24)),
        )
        pygame.draw.circle(surface, bg_col, (cx, cy), r)
        pygame.draw.circle(surface, (min(255, bg_col[0] + 18), min(255, bg_col[1] + 18), min(255, bg_col[2] + 18)), (cx, cy - _k(3)), max(4, int(r * 0.72)))

        # Cloak & Shoulders
        cloak_map = {
            "warrior": (185, 28, 28),
            "archer": (21, 128, 61),
            "mage": (107, 33, 168),
            "assassin": (159, 18, 57),
            "tank": (3, 105, 161),
        }
        cloak_col = cloak_map.get(cls_key, accent)
        pygame.draw.ellipse(surface, cloak_col, (cx - _k(17), cy + _k(4), _k(34), _k(20)))
        pygame.draw.ellipse(surface, accent, (cx - _k(13), cy + _k(6), _k(26), _k(15)))

        # Face & Eyes
        face_y = cy - _k(1)
        pygame.draw.circle(surface, (248, 218, 190), (cx, face_y), _kp(11))
        pygame.draw.circle(surface, (62, 44, 34), (cx, face_y), _kp(11), 1)
        eye_col = (225, 29, 72) if cls_key == "assassin" else (18, 24, 38)
        pygame.draw.circle(surface, eye_col, (cx - _k(4), face_y + _k(1)), _kp(2))
        pygame.draw.circle(surface, eye_col, (cx + _k(4), face_y + _k(1)), _kp(2))

        # Class-specific headgear & emblem weapon accents
        if cls_key == "warrior":
            # Golden horned warrior helm + gleaming sword tip
            pygame.draw.arc(surface, (217, 119, 6), pygame.Rect(cx - _k(12), face_y - _k(14), _k(24), _k(16)), 0.0, math.pi, _kp(4))
            pygame.draw.polygon(surface, (248, 250, 252), [(cx - _k(11), face_y - _k(8)), (cx - _k(19), face_y - _k(19)), (cx - _k(7), face_y - _k(13))])
            pygame.draw.polygon(surface, (248, 250, 252), [(cx + _k(11), face_y - _k(8)), (cx + _k(19), face_y - _k(19)), (cx + _k(7), face_y - _k(13))])
            pygame.draw.line(surface, (253, 224, 71), (cx + _k(14), cy + _k(14)), (cx + _k(22), cy - _k(6)), _kp(3))
            pygame.draw.line(surface, C_GOLD, (cx + _k(12), cy + _k(9)), (cx + _k(19), cy + _k(12)), _kp(2))
        elif cls_key == "archer":
            # Ranger hood + golden feather + bow arc
            hood_pts = [(cx - _k(14), face_y - _k(4)), (cx, face_y - _k(21)), (cx + _k(14), face_y - _k(4))]
            pygame.draw.polygon(surface, (21, 128, 61), hood_pts)
            pygame.draw.polygon(surface, (14, 52, 28), hood_pts, 1)
            pygame.draw.line(surface, (250, 204, 21), (cx + _k(6), face_y - _k(13)), (cx + _k(16), face_y - _k(23)), _kp(2))
            pygame.draw.arc(surface, (161, 98, 42), pygame.Rect(cx + _k(10), cy - _k(10), _k(14), _k(26)), -1.2, 1.2, _kp(3))
        elif cls_key == "mage":
            # Pointed wizard hat with gold band + glowing crystal orb
            pygame.draw.ellipse(surface, (88, 28, 135), (cx - _k(18), face_y - _k(13), _k(36), _k(9)))
            hat_pts = [(cx - _k(12), face_y - _k(9)), (cx + _k(2), face_y - _k(27)), (cx + _k(12), face_y - _k(9))]
            pygame.draw.polygon(surface, (107, 33, 168), hat_pts)
            pygame.draw.polygon(surface, (30, 14, 48), hat_pts, 1)
            pygame.draw.line(surface, C_GOLD, (cx - _k(11), face_y - _k(10)), (cx + _k(11), face_y - _k(10)), _kp(2))
            pygame.draw.circle(surface, (192, 132, 252), (cx + _k(18), cy + _k(6)), _kp(6))
            pygame.draw.circle(surface, (250, 232, 255), (cx + _k(18), cy + _k(6)), _kp(3))
        elif cls_key == "assassin":
            # Crimson ninja headband + face mask + twin dagger glint
            pygame.draw.rect(surface, (159, 18, 57), (cx - _k(12), face_y - _k(11), _k(24), _kp(6)), border_radius=2)
            pygame.draw.line(surface, (225, 29, 72), (cx - _k(11), face_y - _k(8)), (cx - _k(20), face_y - _k(3)), _kp(3))
            pygame.draw.rect(surface, (28, 24, 34), (cx - _k(11), face_y + _k(3), _k(22), _kp(7)), border_radius=2)
            pygame.draw.line(surface, (253, 164, 175), (cx + _k(12), cy + _k(15)), (cx + _k(22), cy + _k(2)), _kp(2))
        else:
            # Tank: steel knight visor helm + gold crest + heavy shield rim
            pygame.draw.rect(surface, (71, 85, 105), (cx - _k(12), face_y - _k(14), _k(24), _kp(12)), border_radius=4)
            pygame.draw.rect(surface, (186, 230, 253), (cx - _k(8), face_y - _k(9), _k(16), _kp(3)))
            pygame.draw.line(surface, C_GOLD, (cx, face_y - _k(16)), (cx, face_y - _k(4)), _kp(2))
            pygame.draw.circle(surface, (30, 64, 175), (cx + _k(17), cy + _k(9)), _kp(8))
            pygame.draw.circle(surface, (147, 197, 253), (cx + _k(17), cy + _k(9)), _kp(8), _kp(2))
            pygame.draw.circle(surface, C_GOLD, (cx + _k(17), cy + _k(9)), _kp(3))

        # Crisp medallion border ring
        pygame.draw.circle(surface, accent, (cx, cy), r, _kp(2))
        pygame.draw.circle(surface, (14, 20, 18), (cx, cy), r + _kp(1), 1)

    def _draw_title_setup(
        self,
        surface: pygame.Surface,
        selected_class: str,
        has_saved: bool,
        mouse_pos: Tuple[int, int] = (0, 0),
        selected_difficulty: str = "normal",
        two_player_mode: bool = False,
        selected_class_p2: str = "mage",
    ) -> None:
        sw, sh = surface.get_size()
        s = self._s
        p = self._p

        # Smooth darkened forest backdrop so the unified setup panel stands out cleanly
        overlay = self._get_alpha_rect(sw, sh, (6, 12, 9), 212)
        surface.blit(overlay, (0, 0))

        self.main_menu_rects.clear()
        self.settings_rects.clear()
        self.load_rect = pygame.Rect(0, 0, 0, 0)
        self.tutorial_btn_rect = pygame.Rect(0, 0, 0, 0)

        # Unified emerald-slate rounded outer container panel (matching PAUSED / GAMEOVER / Tutorial)
        box_w = s(1120)
        box_h = s(596)
        box = pygame.Rect(sw // 2 - box_w // 2, max(s(12), (sh - box_h) // 2), box_w, box_h)
        self._draw_emerald_modal_frame(
            surface,
            box,
            s(58),
            border_color=(98, 124, 108),
            accent_color=C_GOLD,
            header_bg=(28, 42, 35),
            divider_color=(62, 86, 72),
        )

        # Top Header: Clean Title (left) + Sleek Segmented 1P / 2P Switch (right)
        hdr_txt = "雙人合作 · 選擇職業與難度" if two_player_mode else "單人冒險 · 選擇職業與難度"
        self._draw_shadow_text(surface, self.heading_font, hdr_txt, box.x + s(28), box.y + s(18), C_GOLD)

        self.mode_rects.clear()
        tab_track = pygame.Rect(box.right - s(258), box.y + s(15), s(230), s(34))
        self._draw_mc_slot(surface, tab_track)
        mw = (tab_track.width - s(8)) // 2
        mh = tab_track.height - s(6)
        for m_idx, (m_key, m_lbl) in enumerate((("1p", "單人 1P"), ("2p", "雙人 2P"))):
            mrect = pygame.Rect(tab_track.x + s(3) + m_idx * (mw + s(2)), tab_track.y + s(3), mw, mh)
            self.mode_rects[m_key] = mrect
            m_sel = (m_key == "2p") == two_player_mode
            m_hov = mrect.collidepoint(mouse_pos)
            if m_sel:
                pygame.draw.rect(surface, (42, 92, 62), mrect, border_radius=4)
                pygame.draw.rect(surface, C_GOLD, mrect, p(2), border_radius=4)
            elif m_hov:
                pygame.draw.rect(surface, (46, 56, 54), mrect, border_radius=4)
            self._draw_shadow_text(
                surface,
                self.small_font,
                m_lbl,
                mrect.centerx,
                mrect.y + s(5),
                C_GOLD if m_sel else (C_WHITE if m_hov else C_TEXT_MUTED),
                center=True,
            )

        # 5 Hero Class Cards with detailed vector portraits & crisp stat capsules
        self.class_rects.clear()
        pad_x = s(28)
        inner_w = box_w - pad_x * 2
        gap = s(14)
        card_w = (inner_w - gap * 4) // 5
        card_h = s(268 if two_player_mode else 296)
        start_x = box.x + pad_x
        card_y = box.y + s(72)

        style_tags = {
            "mage": "遠程範圍法球",
            "archer": "遠程單體狙擊",
            "warrior": "近戰範圍順劈",
            "assassin": "近戰高爆突襲",
            "tank": "近戰坦護順劈",
        }

        p2_cyan = (125, 211, 252)
        for idx, cls_key in enumerate(HERO_CLASS_ORDER):
            cfg = HERO_CLASSES[cls_key]
            rect = pygame.Rect(start_x + idx * (card_w + gap), card_y, card_w, card_h)
            self.class_rects[cls_key] = rect
            selected = cls_key == selected_class
            selected_p2 = two_player_mode and cls_key == selected_class_p2
            hovered = rect.collidepoint(mouse_pos)

            if selected and selected_p2:
                bg = (26, 48, 48)
                border = C_GOLD
            elif selected:
                bg = (30, 50, 38)
                border = C_GOLD
            elif selected_p2:
                bg = (22, 42, 54)
                border = p2_cyan
            elif hovered:
                bg = (34, 42, 40)
                border = cfg.color
            else:
                bg = (26, 33, 31)
                border = (66, 84, 74)
            self._draw_mc_panel(surface, rect, bg, 242, border, (14, 18, 16))
            # Soft colored top accent strip on selected / P2 / hovered card
            if selected and selected_p2:
                top_w = rect.width - p(6)
                half_top = top_w // 2
                pygame.draw.rect(surface, C_GOLD, (rect.x + p(3), rect.y + p(3), half_top, p(4)))
                pygame.draw.rect(surface, p2_cyan, (rect.x + p(3) + half_top, rect.y + p(3), top_w - half_top, p(4)))
            elif selected:
                pygame.draw.rect(surface, C_GOLD, (rect.x + p(3), rect.y + p(3), rect.width - p(6), p(4)))
            elif selected_p2:
                pygame.draw.rect(surface, p2_cyan, (rect.x + p(3), rect.y + p(3), rect.width - p(6), p(4)))
            elif hovered:
                pygame.draw.rect(surface, cfg.color, (rect.x + p(3), rect.y + p(3), rect.width - p(6), p(4)))

            # Detailed Hero Portrait Medallion (cached per class & radius)
            por_r = s(31 if two_player_mode else 36)
            por_cy = rect.y + s(51 if two_player_mode else 58)
            self._draw_hero_portrait(surface, cls_key, rect.centerx, por_cy, por_r, cfg.color)

            # Top-left hotkey pill [1..5]
            key_pill = pygame.Rect(rect.x + s(10), rect.y + s(12), s(22), s(20))
            pygame.draw.rect(surface, C_GOLD if selected else (20, 26, 24), key_pill, border_radius=4)
            pygame.draw.rect(surface, (12, 16, 14), key_pill, p(1), border_radius=4)
            k_lbl, _ = self._get_cached_text(self.micro_font, f"{idx + 1}", (18, 22, 20) if selected else C_TEXT_MUTED)
            surface.blit(k_lbl, (key_pill.centerx - k_lbl.get_width() // 2, key_pill.y + (key_pill.height - k_lbl.get_height()) // 2))

            # Top-right clean vector rounded badges for P1 / P2 (zero tofu symbols!)
            badge_right = rect.right - s(10)
            if selected_p2:
                p2_pill_w = s(30)
                p2_pill = pygame.Rect(badge_right - p2_pill_w, rect.y + s(12), p2_pill_w, s(20))
                pygame.draw.rect(surface, p2_cyan, p2_pill, border_radius=4)
                b2_lbl, _ = self._get_cached_text(self.micro_font, "P2", (14, 22, 28))
                surface.blit(b2_lbl, (p2_pill.centerx - b2_lbl.get_width() // 2, p2_pill.y + (p2_pill.height - b2_lbl.get_height()) // 2))
                badge_right = p2_pill.x - s(4)
            if selected:
                badge_txt = "P1" if two_player_mode else "已選"
                p1_pill_w = s(30 if two_player_mode else 36)
                b_pill = pygame.Rect(badge_right - p1_pill_w, rect.y + s(12), p1_pill_w, s(20))
                pygame.draw.rect(surface, C_GOLD, b_pill, border_radius=4)
                b_lbl, _ = self._get_cached_text(self.micro_font, badge_txt, (18, 22, 20))
                surface.blit(b_lbl, (b_pill.centerx - b_lbl.get_width() // 2, b_pill.y + (b_pill.height - b_lbl.get_height()) // 2))

            # Class Name & Role Tag
            name_y = por_cy + por_r + s(8 if two_player_mode else 10)
            self._draw_shadow_text(surface, self.font, cfg.zh_name, rect.centerx, name_y, cfg.color, center=True)
            self._draw_shadow_text(surface, self.micro_font, cfg.role_tag, rect.centerx, name_y + s(21 if two_player_mode else 22), C_TEXT_MUTED, center=True)

            # Three Clean Stat Capsules (balanced vertical fill from portrait to skill strip)
            cap_x = rect.x + s(12)
            cap_w = rect.width - s(24)
            cap_h = s(22 if two_player_mode else 24)
            cap_gap = s(6 if two_player_mode else 7)
            cap1_y = name_y + s(40 if two_player_mode else 44)
            capsules = (
                (f"血量 {int(cfg.max_hp)}  ·  傷害 {cfg.damage_mult:.2f}x", C_WHITE),
                (f"{style_tags.get(cls_key, cfg.role_tag)} · {int(cfg.attack_range)}", (186, 226, 206)),
                (f"移速 {cfg.speed_mult:.2f}x  ·  攻速 {cfg.attack_cooldown:.2f}s", (186, 230, 253)),
            )
            for c_idx, (c_txt, c_col) in enumerate(capsules):
                cap = pygame.Rect(cap_x, cap1_y + c_idx * (cap_h + cap_gap), cap_w, cap_h)
                pygame.draw.rect(surface, (18, 24, 22), cap, border_radius=5)
                pygame.draw.rect(surface, (52, 68, 60), cap, p(1), border_radius=5)
                c_surf, _ = self._get_cached_text(self.micro_font, c_txt, c_col)
                self._draw_shadow_text(
                    surface,
                    self.micro_font,
                    c_txt,
                    cap.centerx,
                    cap.y + (cap.height - c_surf.get_height()) // 2,
                    c_col,
                    center=True,
                )

            # Bottom Skill Strip inside Card
            sk_h = s(32 if two_player_mode else 34)
            sk_rect = pygame.Rect(rect.x + s(12), rect.bottom - sk_h - s(12), card_w - s(24), sk_h)
            pygame.draw.rect(surface, (20, 26, 24), sk_rect, border_radius=6)
            sk_bdr = C_GOLD if selected else (p2_cyan if selected_p2 else (62, 78, 70))
            pygame.draw.rect(surface, sk_bdr, sk_rect, p(1), border_radius=6)
            pygame.draw.rect(surface, cfg.color, (sk_rect.x, sk_rect.y + s(4), p(3), sk_rect.height - s(8)), border_radius=2)
            sk_txt = f"[Q] {cfg.skill_name} · {cfg.skill_cooldown:.0f}s"
            sk_col = C_GOLD if selected else ((186, 238, 255) if selected_p2 else C_WHITE)
            sk_surf, _ = self._get_cached_text(self.small_font, sk_txt, sk_col)
            self._draw_shadow_text(
                surface,
                self.small_font,
                sk_txt,
                sk_rect.centerx + s(2),
                sk_rect.y + (sk_rect.height - sk_surf.get_height()) // 2,
                sk_col,
                center=True,
            )

        # Symmetric 2P Selector Buttons + Dual Preview Strip (or 1P Active Skill Detail Strip)
        self.class_rects_p2.clear()
        active_cfg = HERO_CLASSES[selected_class]
        if two_player_mode:
            p2_btn_y = card_y + card_h + s(8)
            p2_h = s(32)
            for idx, cls_key in enumerate(HERO_CLASS_ORDER):
                c2 = HERO_CLASSES[cls_key]
                r2 = pygame.Rect(start_x + idx * (card_w + gap), p2_btn_y, card_w, p2_h)
                self.class_rects_p2[cls_key] = r2
                sel2 = cls_key == selected_class_p2
                hov2 = r2.collidepoint(mouse_pos)
                bg2 = (22, 68, 92) if sel2 else ((36, 48, 56) if hov2 else (24, 30, 34))
                bdr2 = (125, 211, 252) if sel2 else (c2.color if hov2 else (60, 76, 84))
                pygame.draw.rect(surface, bg2, r2, border_radius=6)
                pygame.draw.rect(surface, bdr2, r2, p(2 if sel2 else 1), border_radius=6)
                lbl2 = f"P2 已選 · {c2.zh_name}" if sel2 else "選為 P2"
                self._draw_shadow_text(
                    surface,
                    self.small_font,
                    lbl2,
                    r2.centerx,
                    r2.y + s(7),
                    (186, 238, 255) if sel2 else (C_WHITE if hov2 else C_TEXT_MUTED),
                    center=True,
                )

            # Side-by-side P1 / P2 Co-op Lineup Preview Bar
            prev_y = p2_btn_y + p2_h + s(10)
            prev_h = s(42)
            half_w = (inner_w - gap) // 2
            p1_cfg = HERO_CLASSES[selected_class]
            p2_cfg = HERO_CLASSES[selected_class_p2]

            p1_bar = pygame.Rect(start_x, prev_y, half_w, prev_h)
            pygame.draw.rect(surface, (24, 38, 30), p1_bar, border_radius=7)
            pygame.draw.rect(surface, C_GOLD, p1_bar, p(1), border_radius=7)
            pygame.draw.rect(surface, C_GOLD, (p1_bar.x + s(3), p1_bar.y + s(6), p(4), prev_h - s(12)), border_radius=2)
            self._draw_shadow_text(
                surface,
                self.small_font,
                f"P1 (WASD / SPACE / Q)：{p1_cfg.zh_name} · {p1_cfg.skill_name}",
                p1_bar.centerx + s(4),
                p1_bar.y + s(12),
                (254, 243, 199),
                center=True,
            )

            p2_bar = pygame.Rect(start_x + half_w + gap, prev_y, inner_w - half_w - gap, prev_h)
            pygame.draw.rect(surface, (20, 36, 46), p2_bar, border_radius=7)
            pygame.draw.rect(surface, (125, 211, 252), p2_bar, p(1), border_radius=7)
            pygame.draw.rect(surface, (125, 211, 252), (p2_bar.x + s(3), p2_bar.y + s(6), p(4), prev_h - s(12)), border_radius=2)
            self._draw_shadow_text(
                surface,
                self.small_font,
                f"P2 (方向鍵 / RShift / 斜線)：{p2_cfg.zh_name} · {p2_cfg.skill_name}",
                p2_bar.centerx + s(4),
                p2_bar.y + s(12),
                (186, 238, 255),
                center=True,
            )
            detail_bottom = prev_y + prev_h
        else:
            detail_rect = pygame.Rect(start_x, card_y + card_h + s(14), inner_w, s(46))
            pygame.draw.rect(surface, (24, 34, 30), detail_rect, border_radius=7)
            pygame.draw.rect(surface, active_cfg.color, detail_rect, p(1), border_radius=7)
            pygame.draw.rect(surface, active_cfg.color, (detail_rect.x + s(3), detail_rect.y + s(7), p(4), detail_rect.height - s(14)), border_radius=2)
            self._draw_shadow_text(
                surface,
                self.small_font,
                f"【{active_cfg.zh_name}主動技 · {active_cfg.skill_name}】 {active_cfg.skill_desc}  (冷卻 {active_cfg.skill_cooldown:.1f}s)",
                detail_rect.centerx,
                detail_rect.y + s(14),
                C_WHITE,
                center=True,
            )
            detail_bottom = detail_rect.bottom

        # Integrated 4-Difficulty Segmented Selector Track (zero floating label, zero tofu symbols!)
        self.difficulty_rects.clear()
        diff_track = pygame.Rect(start_x, detail_bottom + s(14), inner_w, s(60))
        pygame.draw.rect(surface, (16, 22, 20), diff_track, border_radius=8)
        pygame.draw.rect(surface, (52, 68, 60), diff_track, p(1), border_radius=8)
        d_pad = s(6)
        d_gap = s(8)
        dw = (diff_track.width - d_pad * 2 - d_gap * (len(DIFFICULTY_ORDER) - 1)) // len(DIFFICULTY_ORDER)
        dh = diff_track.height - d_pad * 2
        for idx, d_key in enumerate(DIFFICULTY_ORDER):
            d_cfg = DIFFICULTY_LEVELS[d_key]
            d_rect = pygame.Rect(diff_track.x + d_pad + idx * (dw + d_gap), diff_track.y + d_pad, dw, dh)
            self.difficulty_rects[d_key] = d_rect
            d_sel = d_key == selected_difficulty
            d_hov = d_rect.collidepoint(mouse_pos)
            dbg = (30, 48, 38) if d_sel else ((34, 42, 42) if d_hov else (22, 28, 26))
            dbdr = d_cfg.color if (d_sel or d_hov) else (50, 62, 58)
            pygame.draw.rect(surface, dbg, d_rect, border_radius=6)
            pygame.draw.rect(surface, dbdr, d_rect, p(2 if d_sel else 1), border_radius=6)
            if d_sel:
                pygame.draw.rect(surface, d_cfg.color, (d_rect.x + s(10), d_rect.y + p(2), d_rect.width - s(20), p(3)), border_radius=2)
            self._draw_shadow_text(
                surface,
                self.font,
                f"{d_cfg.zh_name}  {d_cfg.raider_mult:g}x",
                d_rect.centerx,
                d_rect.y + s(7),
                d_cfg.color if (d_sel or d_hov) else C_WHITE,
                center=True,
            )
            self._draw_shadow_text(
                surface,
                self.micro_font,
                d_cfg.desc,
                d_rect.centerx,
                d_rect.y + s(29),
                C_WHITE if d_sel else C_TEXT_MUTED,
                center=True,
            )

        # Balanced Bottom Action Row: Start Adventure + Back to Main Menu
        btn_y = box.bottom - s(64)
        self.start_rect = pygame.Rect(sw // 2 - s(280), btn_y, s(320), s(46))
        self.setup_back_rect = pygame.Rect(sw // 2 + s(56), btn_y, s(224), s(46))

        start_lbl = (
            f"開始冒險 ({active_cfg.zh_name}+{HERO_CLASSES[selected_class_p2].zh_name}) [Enter]"
            if two_player_mode
            else f"開始冒險 ({active_cfg.zh_name}) [Enter]"
        )
        self._draw_mc_java_button(
            surface,
            self.start_rect,
            start_lbl,
            mouse_pos,
            accent=(52, 134, 68),
            font=self.small_font if two_player_mode else self.font,
        )
        self._draw_mc_java_button(
            surface,
            self.setup_back_rect,
            "返回主選單 [Esc]",
            mouse_pos,
            font=self.font,
        )

    def draw(
        self,
        surface: pygame.Surface,
        player: Player,
        camp: Camp,
        cycle: DayNightCycle,
        zone_name: str,
        boss: Optional[AnimalEntity],
        score: int,
        bosses_slain: int,
        fog: FogOfWar,
        trees: List[TreeNode],
        animals: List[AnimalEntity],
        toast_text: Optional[str],
        mercenaries: Optional[list] = None,
        lumberjacks: Optional[list] = None,
        muted: bool = False,
        elapsed: float = 0.0,
        difficulty: str = "normal",
        tutorial_info: Optional[Tuple[int, int, str, str]] = None,
        mouse_pos: Tuple[int, int] = (0, 0),
        cam_x: float = 0.0,
        cam_y: float = 0.0,
        raid_alert_timer: float = 0.0,
        furnace_under_attack_timer: float = 0.0,
        chests: Optional[list] = None,
        player2: Optional[Player] = None,
    ) -> None:
        sw, sh = surface.get_size()
        self._sync_scale(sw, sh)
        s = self._s

        # 0. Screen-Edge Raid / Furnace-Under-Attack Red Frame & Off-Screen Threat Arrows
        self._draw_raid_and_threat_alerts(
            surface,
            camp,
            cycle,
            animals,
            cam_x,
            cam_y,
            raid_alert_timer,
            furnace_under_attack_timer,
            elapsed,
        )

        # 1. Top-Left Ultra-Light Single-Line Tutorial Hint (no heavy stone box)
        if tutorial_info is not None:
            step_num, total_steps, t_title, t_hint = tutorial_info
            tut_txt = f"任務 {step_num}/{total_steps}: {t_title} · {t_hint}  [Tab收合 / H教學]"
            tw = self._get_cached_text(self.micro_font, tut_txt, C_GOLD)[0].get_width()
            max_tut_w = max(s(180), sw // 2 - s(248))
            if tw > max_tut_w - s(16):
                tut_txt = f"任務 {step_num}/{total_steps}: {t_title}  [Tab / H教學]"
                tw = self._get_cached_text(self.micro_font, tut_txt, C_GOLD)[0].get_width()
            tut_rect = pygame.Rect(s(12), s(12), min(max_tut_w, tw + s(16)), s(24))
            self.tutorial_btn_rect = tut_rect
            surface.blit(self._get_alpha_rect(tut_rect.width, tut_rect.height, (12, 16, 14), 118), (tut_rect.x, tut_rect.y))
            self._draw_shadow_text(surface, self.micro_font, tut_txt, tut_rect.x + s(8), tut_rect.y + s(5), C_GOLD)
        else:
            t_lbl_txt = "[H] 教學"
            tw = self._get_cached_text(self.micro_font, t_lbl_txt, C_TEXT_MUTED)[0].get_width()
            self.tutorial_btn_rect = pygame.Rect(s(12), s(12), tw + s(16), s(22))
            surface.blit(self._get_alpha_rect(self.tutorial_btn_rect.width, self.tutorial_btn_rect.height, (12, 16, 14), 96), (self.tutorial_btn_rect.x, self.tutorial_btn_rect.y))
            self._draw_shadow_text(surface, self.micro_font, t_lbl_txt, self.tutorial_btn_rect.x + s(8), self.tutorial_btn_rect.y + s(4), C_TEXT_MUTED)

        # 2. Top-Center Slim Single-Line Status Strip (Day/Night + Furnace HP + Raiders)
        if cycle.phase == "NIGHT":
            phase_col = C_SKY_NIGHT
            phase_str = f"第 {cycle.night_wave} 夜 · 破曉 {cycle.phase_seconds_left}s"
        elif cycle.phase == "DUSK":
            phase_col = (251, 146, 60)
            phase_str = f"黃昏警戒 · 入夜 {cycle.phase_seconds_left}s"
        else:
            phase_col = C_SKY_DAY
            phase_str = f"第 {cycle.day_number} 日 · 黃昏 {cycle.phase_seconds_left}s"

        alive_raiders = sum(1 for a in animals if a.is_raider and a.alive)
        furn_ratio = camp.furnace_hp / max(1.0, camp.furnace_max_hp)
        furn_danger = furn_ratio <= 0.35 or furnace_under_attack_timer > 0.0

        strip_w = s(468 if alive_raiders > 0 else 412)
        strip_h = s(28)
        strip_rect = pygame.Rect(sw // 2 - strip_w // 2, s(12), strip_w, strip_h)
        strip_bg = (52, 18, 18) if (furn_danger and int(elapsed * 4.0) % 2 == 0) else (14, 18, 16)
        surface.blit(self._get_alpha_rect(strip_w, strip_h, strip_bg, 152), (strip_rect.x, strip_rect.y))
        pygame.draw.rect(surface, (180, 58, 58) if furn_danger else (58, 66, 62), strip_rect, self._p(1))

        self._draw_shadow_text(surface, self.small_font, phase_str, strip_rect.x + s(10), strip_rect.y + s(5), phase_col)
        f_txt = f"熔爐 {int(camp.furnace_hp)}/{int(camp.furnace_max_hp)}"
        f_x = strip_rect.x + s(156)
        self._draw_shadow_text(surface, self.micro_font, f_txt, f_x, strip_rect.y + s(7), (252, 165, 165) if furn_danger else C_GOLD)
        f_txt_w = self._get_cached_text(self.micro_font, f_txt, (252, 165, 165) if furn_danger else C_GOLD)[0].get_width()
        f_bar_x = max(f_x + s(96), f_x + f_txt_w + s(8))
        if alive_raiders > 0:
            r_txt = f"敵軍 {alive_raiders}"
            r_w = self._get_cached_text(self.micro_font, r_txt, C_SKY_NIGHT)[0].get_width()
            r_x = strip_rect.right - r_w - s(10)
            f_bar_w = max(s(72), r_x - f_bar_x - s(12))
        else:
            r_txt = ""
            r_x = 0
            f_bar_w = max(s(88), strip_rect.right - s(10) - f_bar_x)
        self._draw_segmented_bar(
            surface,
            f_bar_x,
            strip_rect.y + s(10),
            f_bar_w,
            self._p(8),
            furn_ratio,
            C_RED_HP if furn_danger else (249, 115, 22),
            segments=10,
        )
        if alive_raiders > 0:
            self._draw_shadow_text(surface, self.micro_font, r_txt, r_x, strip_rect.y + s(7), C_SKY_NIGHT)

        next_top_y = strip_rect.bottom + s(8)
        if boss is not None:
            b_names = {
                "alpha_boss": "Alpha 狼主",
                "beta_boss": "Beta 巨熊王",
                "gamma_boss": "Gamma 深淵領主",
                "delta_boss": "Delta 霜羽梟王",
                "omega_boss": "Omega 蝕林古樹王",
            }
            b_bar = (56, 189, 248) if boss.species == "delta_boss" else ((168, 85, 247) if boss.species == "omega_boss" else (217, 70, 239))
            boss_w = s(360)
            regen_tag = " [脫戰回血]" if (boss.time_since_player_hit >= 6.0 and boss.hp < boss.max_hp) else ""
            self._draw_shadow_text(
                surface,
                self.small_font,
                f"{b_names.get(boss.species, 'Boss')}  {int(boss.hp)}/{int(boss.max_hp)}{regen_tag}",
                sw // 2,
                next_top_y,
                C_GREEN_HP if regen_tag else (245, 208, 254),
                center=True,
            )
            self._draw_segmented_bar(surface, sw // 2 - boss_w // 2, next_top_y + s(19), boss_w, self._p(8), boss.hp / max(1.0, boss.max_hp), b_bar, segments=12)
            next_top_y += s(34)

        if toast_text:
            t_lbl, _ = self._get_cached_text(self.small_font, toast_text, C_GOLD)
            t_w = max(s(180), t_lbl.get_width() + s(24))
            t_box = pygame.Rect(sw // 2 - t_w // 2, next_top_y, t_w, s(24))
            surface.blit(self._get_alpha_rect(t_box.width, t_box.height, (16, 22, 18), 158), (t_box.x, t_box.y))
            self._draw_shadow_text(surface, self.small_font, toast_text, t_box.centerx, t_box.y + s(4), C_GOLD, center=True)

        # 3. Top-Right Minimalist Floating Shadow Text (zero stone box)
        diff_cfg = DIFFICULTY_LEVELS.get(difficulty, DIFFICULTY_LEVELS["normal"])
        tr_line1 = f"Lv.{camp.level}/{MAX_UPGRADE_LEVEL} · {zone_name} · {diff_cfg.zh_name} {diff_cfg.raider_mult:g}x"
        tr_w1 = self._get_cached_text(self.small_font, tr_line1, C_WHITE)[0].get_width()
        self._draw_shadow_text(surface, self.small_font, tr_line1, sw - tr_w1 - s(14), s(12), C_WHITE)

        mute_sfx = " · [靜音]" if muted else ""
        tr_line2 = f"積分 {score:,} · 討伐王 {bosses_slain}{mute_sfx}"
        tr_w2 = self._get_cached_text(self.micro_font, tr_line2, (253, 230, 138))[0].get_width()
        self._draw_shadow_text(surface, self.micro_font, tr_line2, sw - tr_w2 - s(14), s(32), (253, 230, 138))

        # 4. BOTTOM-CENTER PURE MINECRAFT STATUS HUD (floating cleanly, zero dark backing box!)
        status_left = self._draw_minecraft_bottom_hud(surface, player, camp, cycle, score, elapsed, player2=player2)

        # 4b. Minimalist Floating P2 Status (BOTTOM-RIGHT in 2P mode, matching right-hand P2 keyboard controls!)
        if player2 is not None:
            status_right = sw - status_left
            p2_right = sw - s(16)
            p2_y = sh - s(66)
            avail_r = p2_right - status_right - s(18)
            p2_bar_w = max(s(148), min(s(220), avail_r))
            p2_x = p2_right - p2_bar_w
            c2 = player2.class_config
            if player2.is_downed:
                p2_rev_s = max(0, int(math.ceil(player2.downed_auto_timer)))
                p2_hdr = f"P2·{c2.zh_name} [倒地 {p2_rev_s}s · 靠近救援]"
            else:
                p2_hdr = f"P2·{c2.zh_name}  HP {int(player2.hp)}/{int(player2.max_hp)}  包 {player2.backpack_count}/{player2.backpack_capacity}"
            hdr_col = (252, 165, 165) if player2.is_downed else c2.color
            p2_hdr_w = self._get_cached_text(self.micro_font, p2_hdr, hdr_col)[0].get_width()
            self._draw_shadow_text(surface, self.micro_font, p2_hdr, p2_right - p2_hdr_w, p2_y, hdr_col)
            p2_hp_r = player2.hp / max(1.0, player2.max_hp)
            self._draw_segmented_bar(surface, p2_x, p2_y + s(19), p2_bar_w, self._p(7), p2_hp_r, C_GREEN_HP if p2_hp_r > 0.35 else C_RED_HP, segments=10)
            p2_ready = player2.can_use_skill()
            if player2.skill_active_timer > 0.0:
                p2_max_active = 2.0 if player2.hero_class == "assassin" else 5.0
                p2_sk_r = min(1.0, player2.skill_active_timer / p2_max_active)
                p2_sk_bar_col = (52, 211, 153)
                p2_sk_state = f"生效 {player2.skill_active_timer:.1f}s"
                p2_sk_col = (110, 231, 183)
            elif p2_ready:
                p2_sk_r = 1.0
                p2_sk_bar_col = (132, 234, 82)
                p2_sk_state = "就緒"
                p2_sk_col = C_GOLD
            else:
                p2_eff_cd = max(0.1, player2.get_effective_skill_cooldown())
                p2_sk_r = max(0.0, 1.0 - player2.skill_cooldown_left / p2_eff_cd)
                p2_sk_bar_col = (56, 189, 248)
                p2_sk_state = f"{player2.skill_cooldown_left:.1f}s"
                p2_sk_col = C_TEXT_MUTED
            self._draw_segmented_bar(surface, p2_x, p2_y + s(31), p2_bar_w, self._p(5), p2_sk_r, p2_sk_bar_col, segments=10)
            p2_sk_t = f"[/] {c2.skill_name} {p2_sk_state} · 衝刺 {int(player2.stamina)}"
            p2_sk_w = self._get_cached_text(self.micro_font, p2_sk_t, p2_sk_col)[0].get_width()
            self._draw_shadow_text(surface, self.micro_font, p2_sk_t, p2_right - p2_sk_w, p2_y + s(40), p2_sk_col)

        # 5. Circular Fog-Synced Minimap (Top-Right in 2P mode to leave Bottom-Right for P2; Bottom-Right in 1P)
        self._draw_circular_minimap(
            surface,
            player,
            camp,
            fog,
            trees,
            animals,
            mercenaries or (),
            lumberjacks or (),
            elapsed,
            chests or (),
            player2=player2,
            top_right=(player2 is not None),
        )

    def _draw_raid_and_threat_alerts(
        self,
        surface: pygame.Surface,
        camp: Camp,
        cycle: DayNightCycle,
        animals: List[AnimalEntity],
        cam_x: float,
        cam_y: float,
        raid_alert_timer: float,
        furnace_under_attack_timer: float,
        elapsed: float,
    ) -> None:
        """Draw screen-edge flashing red/amber warning vignette, urgent alert banner, and off-screen threat arrows."""
        sw, sh = surface.get_size()
        s = self._s
        furn_low = (camp.furnace_hp / max(1.0, camp.furnace_max_hp)) <= 0.35
        dusk_warn = cycle.phase == "DUSK" and cycle.phase_seconds_left <= 6

        # 1. Screen-edge flashing vignette border
        is_red_alert = furnace_under_attack_timer > 0.0 or raid_alert_timer > 0.0 or furn_low
        if is_red_alert or dusk_warn:
            pulse = 0.5 + 0.5 * math.sin(elapsed * (9.0 if is_red_alert else 5.5))
            base_col = (235, 36, 46) if is_red_alert else (245, 145, 24)
            max_a = int((125 if is_red_alert else 75) * (0.45 + 0.55 * pulse))
            thick = s(22 if is_red_alert else 14)

            # 3 layered translucent edge strips for a smooth warning vignette (no obstructing top banner)
            for layer in range(3):
                t_layer = max(2, int(thick * (1.0 - layer * 0.30)))
                a_layer = max(8, (int(max_a * (0.45 if layer == 0 else (0.35 if layer == 1 else 0.55))) // 8) * 8)
                top_s = self._get_alpha_rect(sw, t_layer, base_col, a_layer)
                surface.blit(top_s, (0, 0))
                surface.blit(top_s, (0, sh - t_layer))
                side_s = self._get_alpha_rect(t_layer, max(1, sh - t_layer * 2), base_col, a_layer)
                surface.blit(side_s, (0, t_layer))
                surface.blit(side_s, (sw - t_layer, t_layer))

        # 2. Off-screen directional arrows for incoming night raiders & attacked camp
        margin = s(34)
        cx_scr = sw * 0.5
        cy_scr = sh * 0.5

        def _draw_edge_arrow(wx: float, wy: float, col: Tuple[int, int, int], size: int, label: Optional[str] = None) -> None:
            sx = wx - cam_x
            sy = wy - cam_y
            if margin <= sx <= sw - margin and margin <= sy <= sh - margin:
                return
            ang = math.atan2(sy - cy_scr, sx - cx_scr)
            ca, sa = math.cos(ang), math.sin(ang)
            tx = (sw * 0.5 - margin) / max(0.001, abs(ca))
            ty = (sh * 0.5 - margin) / max(0.001, abs(sa))
            t = min(tx, ty)
            ax = int(cx_scr + ca * t)
            ay = int(cy_scr + sa * t)
            tip = (int(ax + ca * size), int(ay + sa * size))
            left = (int(ax - ca * (size * 0.6) - sa * (size * 0.65)), int(ay - sa * (size * 0.6) + ca * (size * 0.65)))
            right = (int(ax - ca * (size * 0.6) + sa * (size * 0.65)), int(ay - sa * (size * 0.6) - ca * (size * 0.65)))
            pygame.draw.polygon(surface, col, (tip, left, right))
            pygame.draw.polygon(surface, (16, 16, 18), (tip, left, right), self._p(2))
            if label:
                lx = int(ax - ca * (size + s(14)))
                ly = int(ay - sa * (size + s(10))) - s(6)
                self._draw_shadow_text(surface, self.micro_font, label, lx, ly, col, center=True)

        if furnace_under_attack_timer > 0.0:
            _draw_edge_arrow(camp.x, camp.y, (255, 90, 90), s(14), "營地遇襲")

        offscreen_raiders = [
            a
            for a in animals
            if a.alive
            and a.is_raider
            and not (margin <= (a.x - cam_x) <= sw - margin and margin <= (a.y - cam_y) <= sh - margin)
        ]
        offscreen_raiders.sort(key=lambda a: (0 if a.is_boss else 1, math.hypot(a.x - (cam_x + cx_scr), a.y - (cam_y + cy_scr))))
        for raider in offscreen_raiders[:8]:
            _draw_edge_arrow(
                raider.x,
                raider.y,
                C_GOLD if raider.is_boss else (248, 82, 82),
                s(12 if raider.is_boss else 9),
                "王!" if raider.is_boss else None,
            )

    def _draw_minecraft_bottom_hud(
        self,
        surface: pygame.Surface,
        player: Player,
        camp: Camp,
        cycle: DayNightCycle,
        score: int,
        elapsed: float,
        player2: Optional[Player] = None,
    ) -> int:
        sw, sh = surface.get_size()
        s = self._s
        slot_sz = s(48)
        slot_count = 9
        bar_w = slot_sz * slot_count
        bar_x = sw // 2 - bar_w // 2
        hotbar_y = sh - slot_sz - s(10)
        status_left = bar_x

        # Pure Minecraft floating status icons directly over the world (zero dark status_bg box)
        icon_step = s(16)

        # A. Armor Row (10 blocky armor icons above Hearts)
        armor_pct = player.armor_reduction
        armor_units = int(round((armor_pct / 0.85) * 20))
        armor_y = hotbar_y - s(68)
        for i in range(10):
            u = armor_units - i * 2
            st = "full" if u >= 2 else ("half" if u == 1 else "empty")
            self._draw_mc_armor(surface, bar_x + i * icon_step, armor_y, st)
        self._draw_shadow_text(surface, self.micro_font, f"防 {int(armor_pct * 100)}%", bar_x + s(164), armor_y, (186, 212, 232))

        # B. Hearts Row (10 blocky Minecraft hearts)
        hp_ratio = max(0.0, min(1.0, player.hp / max(1.0, player.max_hp)))
        heart_units = int(math.ceil(hp_ratio * 20.0)) if player.hp > 0.0 else 0
        low_flash = hp_ratio <= 0.30 and int(elapsed * 8.0) % 2 == 0
        hearts_y = hotbar_y - s(50)
        for i in range(10):
            u = heart_units - i * 2
            st = "full" if u >= 2 else ("half" if u == 1 else "empty")
            jitter = self._p(1) if (low_flash and (i + int(elapsed * 12)) % 2 == 0) else 0
            self._draw_mc_heart(surface, bar_x + i * icon_step, hearts_y + jitter, st, low_flash=low_flash)
        hp_col = (252, 165, 165) if hp_ratio <= 0.35 else C_WHITE
        self._draw_shadow_text(surface, self.micro_font, f"{int(player.hp)}/{int(player.max_hp)}", bar_x + s(164), hearts_y + s(1), hp_col)

        # C. Active Buff / Hero Class Tag (explicitly labels P1 in 2P co-op for intuitive P1 <-> P2 mapping)
        cfg = player.class_config
        if player.is_downed:
            p1_rev_s = max(0, int(math.ceil(player.downed_auto_timer)))
            buff_str = f"P1·{cfg.zh_name} [倒地 {p1_rev_s}s]"
            buff_col = (252, 165, 165)
        else:
            p1_prefix = f"P1·{cfg.zh_name}" if player2 is not None else f"{cfg.zh_name}"
            buff_parts: List[str] = [p1_prefix]
            if player.is_invisible:
                buff_parts.append(f"隱形 {player.invisible_timer:.1f}s")
            if player.assassin_buff_timer > 0.0:
                buff_parts.append("爆傷加速")
            if player.tank_buff_timer > 0.0:
                buff_parts.append(f"嘲諷 {player.tank_buff_timer:.1f}s")
            buff_str = " · ".join(buff_parts)
            buff_col = cfg.color
        bw_px = self._get_cached_text(self.micro_font, buff_str, buff_col)[0].get_width()
        self._draw_shadow_text(surface, self.micro_font, buff_str, bar_x + bar_w - bw_px, armor_y, buff_col)

        # D. Stamina / Sprint Row (10 blocky cyan sprint icons, right-to-left)
        stam_ratio = max(0.0, min(1.0, player.stamina / max(1.0, player.max_stamina)))
        stam_units = int(round(stam_ratio * 20.0))
        stam_x0 = bar_x + bar_w - icon_step * 10
        for i in range(10):
            u = stam_units - (9 - i) * 2
            st = "full" if u >= 2 else ("half" if u == 1 else "empty")
            self._draw_mc_stamina(surface, stam_x0 + i * icon_step, hearts_y, st)

        # E. Slim Minecraft XP-Style Skill Charge Bar with clean short label ABOVE the bar (zero overlap!)
        xp_y = hotbar_y - s(13)
        ready = player.can_use_skill()
        if player.skill_active_timer > 0.0:
            sk_col = (52, 211, 153)
            max_active = 2.0 if player.hero_class == "assassin" else 5.0
            sk_ratio = min(1.0, player.skill_active_timer / max_active)
            sk_label = f"[Q] {cfg.skill_name} {player.skill_active_timer:.1f}s"
        elif ready:
            sk_col = (126, 232, 74)
            sk_ratio = 1.0
            sk_label = f"[Q] {cfg.skill_name}"
        else:
            sk_col = (56, 189, 248)
            eff_cd = max(0.1, player.get_effective_skill_cooldown())
            sk_ratio = max(0.0, 1.0 - player.skill_cooldown_left / eff_cd)
            sk_label = f"[Q] {player.skill_cooldown_left:.1f}s"

        self._draw_shadow_text(surface, self.micro_font, sk_label, sw // 2, xp_y - s(19), (178, 255, 118) if ready else C_WHITE, center=True)
        self._draw_segmented_bar(surface, bar_x, xp_y, bar_w, self._p(7), sk_ratio, sk_col, segments=18)

        # F. Clean 9-Slot Minecraft Hotbar (2 crisp lines per slot: top label + primary value)
        fpad = self._p(2)
        hotbar_frame = pygame.Rect(bar_x - fpad, hotbar_y - fpad, bar_w + fpad * 2, slot_sz + fpad * 2)
        surface.blit(self._get_alpha_rect(hotbar_frame.width, hotbar_frame.height, (26, 28, 32), 192), (hotbar_frame.x, hotbar_frame.y))
        pygame.draw.rect(surface, (14, 16, 18), hotbar_frame, self._p(2))

        excluded_cls = {player.hero_class}
        if player2 is not None:
            excluded_cls.add(player2.hero_class)
        max_merc_pool = len([c for c in HERO_CLASS_ORDER if c not in excluded_cls])
        unlocked_mercs = min(get_unlocked_mercenary_slots(cycle.night_wave), max_merc_pool)
        max_lumb = get_max_lumberjacks(camp.level)

        slots_meta = [
            ("武器", f"Lv.{player.weapon_level}", cfg.color, False),
            ("技能", "就緒" if ready else f"{player.skill_cooldown_left:.0f}s", C_GOLD if ready else (125, 211, 252), ready),
            ("衝刺", f"{int(player.stamina)}%", C_CYAN_DASH, player.is_dashing),
            ("木材", f"{camp.wood}", (245, 194, 122), False),
            ("生肉", f"{camp.meat}", (252, 165, 165), False),
            ("背包", f"{player.backpack_count}/{player.backpack_capacity}", C_GOLD if player.is_backpack_full else C_GREEN_HP, player.is_backpack_full),
            ("傭兵", f"{len(camp.hired_mercenaries)}/{unlocked_mercs}", (186, 230, 253), False),
            ("伐木", f"{camp.hired_lumberjacks}/{max_lumb}", (253, 230, 138), False),
            ("戰靴", f"Lv.{player.boots_level}", (167, 243, 208), False),
        ]

        spad = self._p(2)
        for idx, (s_top, s_val, s_col, is_hi) in enumerate(slots_meta):
            sr = pygame.Rect(bar_x + idx * slot_sz + spad, hotbar_y + spad, slot_sz - spad * 2, slot_sz - spad * 2)
            self._draw_mc_slot(surface, sr, C_GOLD if is_hi else None)
            self._draw_shadow_text(surface, self.micro_font, s_top, sr.centerx, sr.y + s(5), C_TEXT_MUTED, center=True)
            self._draw_shadow_text(surface, self.small_font, s_val, sr.centerx, sr.y + s(22), s_col, center=True)

        return status_left

    def _draw_circular_minimap(
        self,
        surface: pygame.Surface,
        player: Player,
        camp: Camp,
        fog: FogOfWar,
        trees: List[TreeNode],
        animals: List[AnimalEntity],
        mercenaries,
        lumberjacks,
        elapsed: float,
        chests=(),
        player2: Optional[Player] = None,
        top_right: bool = False,
    ) -> None:
        sw, sh = surface.get_size()
        s = self._s
        r = s(64 if top_right else 68)
        cx = sw - r - s(16)
        cy = (s(56) + r) if top_right else (sh - r - s(14))
        scale = r / WORLD_RADIUS

        pygame.draw.circle(surface, (11, 22, 16), (cx, cy), r)

        next_locked = next((b for b in RING_BANDS if camp.level < b.required_camp_level), None)
        for band in reversed(RING_BANDS):
            if camp.level >= band.required_camp_level:
                pygame.draw.circle(surface, (40, 74, 52), (cx, cy), int(band.max_radius * scale), 1)
        if next_locked is not None:
            pygame.draw.circle(surface, (200, 125, 24), (cx, cy), int(next_locked.min_radius * scale), self._p(1))

        dot_t = self._p(2)
        for t in trees:
            if not t.alive or not fog.is_point_visible(t.x, t.y):
                continue
            mx = int(cx + (t.x - CAMP_CENTER_X) * scale)
            my = int(cy + (t.y - CAMP_CENTER_Y) * scale)
            pygame.draw.rect(surface, (250, 204, 21) if t.is_golden else (74, 222, 128), (mx, my, dot_t, dot_t))

        ch_r = self._p(3)
        for ch in chests:
            if getattr(ch, "opened", True) or not fog.is_point_visible(ch.x, ch.y):
                continue
            mx = int(cx + (ch.x - CAMP_CENTER_X) * scale)
            my = int(cy + (ch.y - CAMP_CENTER_Y) * scale)
            rarity_key = getattr(ch, "rarity", "rare")
            ch_col = CHEST_RARITIES.get(rarity_key, CHEST_RARITIES["rare"])["color"]
            diamond = [(mx, my - ch_r), (mx + ch_r, my), (mx, my + ch_r), (mx - ch_r, my)]
            pygame.draw.polygon(surface, ch_col, diamond)
            pygame.draw.polygon(surface, (16, 20, 24), diamond, 1)

        pulse_boss = max(3, int(round((4 + math.sin(elapsed * 6.0) * 1.5) * self._ui_scale)))
        for a in animals:
            if not a.alive or not fog.is_point_visible(a.x, a.y):
                continue
            mx = int(cx + (a.x - CAMP_CENTER_X) * scale)
            my = int(cy + (a.y - CAMP_CENTER_Y) * scale)
            if a.is_boss:
                pygame.draw.circle(surface, C_GOLD, (mx, my), pulse_boss, self._p(1))
                pygame.draw.circle(surface, C_GOLD, (mx, my), self._p(3))
            else:
                pygame.draw.circle(surface, (248, 113, 113) if a.is_raider else C_RED_HP, (mx, my), self._p(2))

        for lj in lumberjacks:
            mx = int(cx + (lj.x - CAMP_CENTER_X) * scale)
            my = int(cy + (lj.y - CAMP_CENTER_Y) * scale)
            pygame.draw.circle(surface, (251, 191, 36), (mx, my), self._p(2))

        for m in mercenaries:
            mx = int(cx + (m.x - CAMP_CENTER_X) * scale)
            my = int(cy + (m.y - CAMP_CENTER_Y) * scale)
            pygame.draw.circle(surface, m.cfg.color, (mx, my), self._p(3))

        pygame.draw.circle(surface, (245, 158, 11), (cx, cy), self._p(4))
        px = int(cx + (player.x - CAMP_CENTER_X) * scale)
        py = int(cy + (player.y - CAMP_CENTER_Y) * scale)
        pygame.draw.circle(surface, C_WHITE, (px, py), self._p(4))
        pygame.draw.circle(surface, (15, 20, 18), (px, py), self._p(4), self._p(1))
        if player2 is not None:
            p2x = int(cx + (player2.x - CAMP_CENTER_X) * scale)
            p2y = int(cy + (player2.y - CAMP_CENTER_Y) * scale)
            pygame.draw.circle(surface, (125, 211, 252), (p2x, p2y), self._p(4))
            pygame.draw.circle(surface, (15, 20, 18), (p2x, p2y), self._p(4), self._p(1))

        pygame.draw.circle(surface, MC_STONE_LIGHT, (cx, cy), r, self._p(2))
        self._draw_shadow_text(surface, self.micro_font, "N", cx, cy - r + s(2), C_GOLD, center=True)

    def draw_tutorial_modal(
        self,
        surface: pygame.Surface,
        difficulty: str = "normal",
        mouse_pos: Tuple[int, int] = (0, 0),
    ) -> None:
        """Full illustrated Deep-Emerald Slate Tutorial / Survival Guide overlay toggled via [H]."""
        sw, sh = surface.get_size()
        self._sync_scale(sw, sh)
        s = self._s
        p = self._p

        overlay = self._get_alpha_rect(sw, sh, (6, 12, 9), 216)
        surface.blit(overlay, (0, 0))

        box_w, box_h = s(860), s(544)
        box = pygame.Rect(sw // 2 - box_w // 2, max(s(12), (sh - box_h) // 2), box_w, box_h)
        self.tutorial_box_rect = box
        self._draw_emerald_modal_frame(surface, box, s(72))

        self._draw_shadow_text(surface, self.heading_font, "Forest Adventure · 完整新手攻略與操作教學", box.centerx, box.y + s(16), C_GOLD, center=True)
        diff_cfg = DIFFICULTY_LEVELS.get(difficulty, DIFFICULTY_LEVELS["normal"])
        self._draw_shadow_text(
            surface,
            self.small_font,
            f"當前難度：{diff_cfg.zh_name} ({diff_cfg.desc})  |  閱讀時遊戲會自動暫停",
            box.centerx,
            box.y + s(48),
            diff_cfg.color,
            center=True,
        )

        cards = [
            (
                "1. 基礎操作與同機雙人 (2P)",
                (134, 239, 172),
                [
                    "- 單人：WASD/方向鍵移動、SPACE 衝刺、Q 放技能",
                    "- 雙人：P1 用 WASD/SPACE/Q，P2 用方向鍵/RShift/斜線",
                    "- 靠近樹或敵人自動攻擊；法球擊殺敵人有機率掉裝備箱",
                    "- 雙人倒地時隊友靠近可救援，或 12 秒後自動復活",
                ],
            ),
            (
                "2. 採集、卸貨與營地建設",
                C_GOLD,
                [
                    "- 砍樹得木材、狩獵得生肉，裝滿會顯示 [已滿]",
                    "- 走進熔爐旁的「琥珀虛線圈」自動卸貨進營地",
                    f"- 站在 8 座設施踩點上讀條升級（最高 Lv.{MAX_UPGRADE_LEVEL}）",
                    "- 需先升級「營地熔爐」，才能解鎖更高設施與外環",
                ],
            ),
            (
                f"3. {len(RING_BANDS)} 環解鎖與五大 Boss",
                (251, 146, 60),
                [
                    f"- 森林由內而外共 {len(RING_BANDS)} 環，外環資源與寶箱更稀有",
                    "- 已解鎖環的怪物可跨環自由追擊；營地聖所內自動回血",
                    "- 9 環 Delta 霜羽梟王施放寒霜冰錐＋新星緩速後撤",
                    "- 10 環 Omega 古樹王會定身召狼，擊殺必掉史詩/傳說箱",
                ],
            ),
            (
                "4. 晝夜獸潮與四種難度",
                C_SKY_NIGHT,
                [
                    "- 白天安全採集並自動修復圍牆、箭塔與熔爐",
                    "- 入夜獸潮進攻，第 3/6/9/12/15 夜依序派出五階 Boss",
                    "- 簡單 0.5x / 普通 0.75x / 困難 1.0x / 極難 1.5x",
                    f"- 熔爐升至 Lv.{MAX_UPGRADE_LEVEL} 即可獲勝，並可選擇進入無盡模式",
                ],
            ),
            (
                "5. 招募傭兵與伐木工",
                (125, 211, 252),
                [
                    "- 每撐過 1 夜解鎖 1 位未選職業傭兵（最多 4 位）",
                    "- 傭兵會自動戰鬥、施放技能、撿拾掉落物並回營存貨",
                    "- 伐木工白天自動砍樹搬運，夜晚會自動回營地避難",
                    "- 夥伴倒地不會永久死亡，會退回熔爐休養至滿血",
                ],
            ),
            (
                "6. 野外裝備寶箱與 HUD",
                (216, 180, 254),
                [
                    "- 靠近裝備寶箱讀條開啟，永久強化攻/血/速/減傷/冷卻",
                    "- 角色總減傷上限 85%、技能冷卻縮減上限 45%",
                    "- 底部 9 格快捷欄即時顯示武器、資源、背包與夥伴",
                    "- 按 F11 切換原生全螢幕，P 暫停可查看雙方裝備總覽",
                ],
            ),
        ]

        cw, ch, gx, gy = s(398), s(120), s(16), s(12)
        sx0 = box.centerx - (2 * cw + gx) // 2
        sy0 = box.y + s(86)
        for idx, (ctitle, ccol, lines) in enumerate(cards):
            ci = idx % 2
            ri = idx // 2
            crect = pygame.Rect(sx0 + ci * (cw + gx), sy0 + ri * (ch + gy), cw, ch)
            pygame.draw.rect(surface, (25, 35, 31), crect, border_radius=8)
            pygame.draw.rect(surface, (58, 78, 68), crect, p(1), border_radius=8)
            pygame.draw.rect(surface, ccol, (crect.x + s(10), crect.y + p(1), crect.width - s(20), p(3)), border_radius=2)
            self._draw_shadow_text(surface, self.small_font, ctitle, crect.x + s(12), crect.y + s(10), ccol)
            for l_idx, line in enumerate(lines):
                self._draw_shadow_text(surface, self.micro_font, line, crect.x + s(12), crect.y + s(34 + l_idx * 20), C_WHITE)

        self.tutorial_close_rect = pygame.Rect(box.centerx - s(140), box.bottom - s(56), s(280), s(42))
        self._draw_mc_java_button(
            surface,
            self.tutorial_close_rect,
            "我知道了，關閉教學 [H / ESC]",
            mouse_pos,
            accent=(52, 134, 68),
            font=self.small_font,
        )

    def draw_pause_or_gameover(
        self,
        surface: pygame.Surface,
        state: str,
        outcome: str,
        defeat_reason: str,
        player: Player,
        camp: Camp,
        best_wave: int,
        score: int,
        bosses_slain: int,
        mouse_pos: Tuple[int, int] = (0, 0),
        difficulty: str = "normal",
        player2: Optional[Player] = None,
        toast_text: Optional[str] = None,
    ) -> None:
        sw, sh = surface.get_size()
        self._sync_scale(sw, sh)
        s = self._s
        p = self._p

        overlay = self._get_alpha_rect(sw, sh, (6, 12, 9), 216)
        surface.blit(overlay, (0, 0))

        self.modal_buttons.clear()
        diff_cfg = DIFFICULTY_LEVELS.get(difficulty, DIFFICULTY_LEVELS["normal"])

        if state == "PAUSED":
            is_2p = player2 is not None
            box_w = s(780)
            box_h = s(568 if is_2p else 544)
            box = pygame.Rect(sw // 2 - box_w // 2, max(s(10), (sh - box_h) // 2), box_w, box_h)

            # Unified Deep-Emerald Slate Rounded Container (matching SETUP screen aesthetic)
            self._draw_emerald_modal_frame(surface, box, s(74))

            self._draw_shadow_text(surface, self.heading_font, "營地暫停中 · 設施總覽", box.centerx, box.y + s(13), C_GOLD, center=True)

            # Top Compact Info Capsules (Role / Difficulty / Mercs / Lumberjacks / Score)
            role_txt = (
                f"P1:{player.class_config.zh_name} · P2:{player2.class_config.zh_name}"
                if is_2p and player2 is not None
                else f"職業：{player.class_config.zh_name}"
            )
            info_pills = [
                (role_txt, player.class_config.color),
                (f"難度：{diff_cfg.zh_name} {diff_cfg.raider_mult:g}x", diff_cfg.color),
                (f"傭兵：{len(camp.hired_mercenaries)}", (186, 230, 253)),
                (f"伐木工：{camp.hired_lumberjacks}/{get_max_lumberjacks(camp.level)}", (253, 230, 138)),
                (f"積分：{score:,}", C_GOLD),
            ]
            pill_gap = s(8)
            pill_h = s(22)
            pill_widths = [self._get_cached_text(self.micro_font, t, col)[0].get_width() + s(18) for t, col in info_pills]
            total_pw = sum(pill_widths) + pill_gap * (len(info_pills) - 1)
            px_cur = box.centerx - total_pw // 2
            py_cur = box.y + s(46)
            for (ptxt, pcol), pw in zip(info_pills, pill_widths):
                prect = pygame.Rect(px_cur, py_cur, pw, pill_h)
                self._draw_pill_badge(surface, prect, ptxt, pcol, bg_color=(16, 24, 21), border_color=(52, 72, 62), radius=6)
                px_cur += pw + pill_gap

            # 2x4 Rounded Deep-Emerald Facility Cards
            facilities = [
                ("furnace", "營地熔爐", camp.level),
                ("wall", "圍牆防禦", camp.wall_level),
                ("tower", "箭塔防線", camp.tower_level),
                ("weapon", "武器鋪", player.weapon_level),
                ("armor", "防具鋪", player.armor_level),
                ("backpack", "背包擴充", player.backpack_level),
                ("boots", "移動速度", player.boots_level),
                ("boost", "體力回復", player.boost_level),
            ]
            pad_x = s(24)
            inner_w = box_w - pad_x * 2
            gx, gy = s(12), s(10)
            cell_w = (inner_w - gx * 3) // 4
            cell_h = s(98)
            start_x = box.x + pad_x
            start_y = box.y + s(88)
            ico_sz = max(24, s(40))

            for idx, (fkey, fname, flvl) in enumerate(facilities):
                col_i = idx % 4
                row_i = idx // 4
                cx_card = start_x + col_i * (cell_w + gx)
                cw_cur = (start_x + inner_w - cx_card) if col_i == 3 else cell_w
                crect = pygame.Rect(cx_card, start_y + row_i * (cell_h + gy), cw_cur, cell_h)
                is_max = flvl >= MAX_UPGRADE_LEVEL
                f_cfg = get_upgrade_config(fkey, flvl)
                f_open = can_upgrade_facility(fkey, flvl, camp.level)
                f_ready = f_cfg is not None and f_open and camp.wood >= f_cfg[1] and camp.meat >= f_cfg[2]

                card_bg = (24, 46, 34) if f_ready else ((32, 34, 24) if is_max else (24, 33, 30))
                card_bdr = C_GREEN_HP if f_ready else (C_GOLD if is_max else (58, 76, 66))
                pygame.draw.rect(surface, card_bg, crect, border_radius=8)
                pygame.draw.rect(surface, card_bdr, crect, p(2 if (f_ready or is_max) else 1), border_radius=8)
                if f_ready or is_max:
                    pygame.draw.rect(
                        surface,
                        C_GREEN_HP if f_ready else C_GOLD,
                        (crect.x + s(10), crect.y + p(1), crect.width - s(20), p(3)),
                        border_radius=2,
                    )

                ico_rect = pygame.Rect(crect.x + s(10), crect.y + s(13), ico_sz, ico_sz)
                icon = load_facility_icon(fkey, ico_sz)
                if icon is not None:
                    surface.blit(icon, (ico_rect.x, ico_rect.y))
                pygame.draw.rect(surface, card_bdr, ico_rect, p(1), border_radius=4)

                tx = crect.x + s(58)
                self._draw_shadow_text(surface, self.small_font, fname, tx, crect.y + s(10), C_WHITE)
                self._draw_shadow_text(surface, self.font, f"Lv.{flvl}/{MAX_UPGRADE_LEVEL}", tx, crect.y + s(28), C_GOLD if is_max else C_GREEN_HP)

                # Compact status pill badge
                if is_max:
                    st_txt, st_col, st_bg, st_bdr = "MAX", C_GOLD, (56, 46, 18), C_GOLD
                elif not f_open:
                    st_txt, st_col, st_bg, st_bdr = f"需熔爐 Lv.{flvl + 1}", (251, 191, 36), (54, 38, 16), (180, 128, 36)
                elif f_ready:
                    st_txt, st_col, st_bg, st_bdr = "可升級", (134, 239, 172), (22, 68, 42), C_GREEN_HP
                else:
                    st_txt, st_col, st_bg, st_bdr = f"木{f_cfg[1]} 肉{f_cfg[2]}", C_TEXT_MUTED, (18, 25, 22), (52, 68, 60)

                st_w = min(crect.right - tx - s(8), self._get_cached_text(self.micro_font, st_txt, st_col)[0].get_width() + s(12))
                st_rect = pygame.Rect(tx, crect.y + s(51), max(s(42), st_w), s(19))
                self._draw_pill_badge(surface, st_rect, st_txt, st_col, bg_color=st_bg, border_color=st_bdr, radius=5)

                # Smooth rounded 10-step level bar
                bar_r = pygame.Rect(crect.x + s(10), crect.bottom - s(16), crect.width - s(20), p(7))
                pygame.draw.rect(surface, (14, 20, 18), bar_r, border_radius=3)
                fill_w = max(p(3), int(bar_r.width * min(1.0, flvl / MAX_UPGRADE_LEVEL)))
                bar_col = C_GOLD if is_max else (C_GREEN_HP if f_ready else (56, 189, 148))
                pygame.draw.rect(surface, bar_col, (bar_r.x, bar_r.y, fill_w, bar_r.height), border_radius=3)
                for seg_i in range(1, MAX_UPGRADE_LEVEL):
                    sx = bar_r.x + int(bar_r.width * (seg_i / MAX_UPGRADE_LEVEL))
                    pygame.draw.line(surface, (20, 29, 25), (sx, bar_r.y), (sx, bar_r.bottom - 1), p(1))

            # Modernized Equipment Bonus Section
            def _player_eq_pills(pl: Player) -> List[Tuple[str, Tuple[int, int, int]]]:
                atk = int(round(pl.bonus_attack_pct * 100))
                hp_b = int(round(pl.bonus_max_hp))
                spd = int(round(pl.bonus_speed_pct * 100))
                arm = int(round(pl.bonus_armor_pct * 100))
                cdr = int(round(pl.bonus_cdr_pct * 100))
                arm_cap = "(滿)" if pl.armor_reduction >= 0.85 - 1e-6 else ""
                cdr_cap = "(滿)" if pl.bonus_cdr_pct >= 0.45 - 1e-6 else ""
                return [
                    (f"攻擊 +{atk}%", (251, 146, 60) if atk > 0 else C_TEXT_MUTED),
                    (f"血量 +{hp_b}", C_GREEN_HP if hp_b > 0 else C_TEXT_MUTED),
                    (f"移速 +{spd}%", C_CYAN_DASH if spd > 0 else C_TEXT_MUTED),
                    (f"減傷 +{arm}%{arm_cap}", (125, 211, 252) if (arm > 0 or arm_cap) else C_TEXT_MUTED),
                    (f"冷卻 -{cdr}%{cdr_cap}", (216, 180, 254) if (cdr > 0 or cdr_cap) else C_TEXT_MUTED),
                ]

            eq_y = start_y + 2 * cell_h + gy + s(12)
            if is_2p and player2 is not None:
                eq_h = s(100)
                half_w = (inner_w - gx) // 2
                for p_idx, (pl_obj, p_tag, p_accent) in enumerate(
                    ((player, "P1", C_GOLD), (player2, "P2", (125, 211, 252)))
                ):
                    ecard = pygame.Rect(start_x + p_idx * (half_w + gx), eq_y, half_w if p_idx == 0 else (inner_w - half_w - gx), eq_h)
                    has_eq = bool(pl_obj.collected_equipment)
                    pygame.draw.rect(surface, (23, 33, 29), ecard, border_radius=8)
                    pygame.draw.rect(surface, p_accent if has_eq else (56, 74, 66), ecard, p(1), border_radius=8)
                    pygame.draw.rect(surface, p_accent, (ecard.x + s(2), ecard.y + s(8), p(3), ecard.height - s(16)), border_radius=2)

                    hdr = f"{p_tag} · {pl_obj.class_config.zh_name} ({len(pl_obj.collected_equipment)}件 · 背包 {pl_obj.backpack_count}/{pl_obj.backpack_capacity})"
                    self._draw_shadow_text(surface, self.small_font, hdr, ecard.x + s(14), ecard.y + s(8), p_accent)

                    pills = _player_eq_pills(pl_obj)
                    row_gap = s(6)
                    # Row 1: 3 pills (Atk / HP / Spd)
                    r1_y = ecard.y + s(34)
                    r1_w = (ecard.width - s(24) - row_gap * 2) // 3
                    for j, (ptxt, pcol) in enumerate(pills[:3]):
                        px_p = ecard.x + s(12) + j * (r1_w + row_gap)
                        pw_p = (ecard.right - s(12) - px_p) if j == 2 else r1_w
                        self._draw_pill_badge(surface, pygame.Rect(px_p, r1_y, pw_p, s(25)), ptxt, pcol, bg_color=(16, 23, 20), border_color=(46, 62, 54), radius=5)
                    # Row 2: 2 pills (Armor / CDR)
                    r2_y = ecard.y + s(65)
                    r2_w = (ecard.width - s(24) - row_gap) // 2
                    for j, (ptxt, pcol) in enumerate(pills[3:]):
                        px_p = ecard.x + s(12) + j * (r2_w + row_gap)
                        pw_p = (ecard.right - s(12) - px_p) if j == 1 else r2_w
                        self._draw_pill_badge(surface, pygame.Rect(px_p, r2_y, pw_p, s(25)), ptxt, pcol, bg_color=(16, 23, 20), border_color=(46, 62, 54), radius=5)
                eq_bottom = eq_y + eq_h
            else:
                eq_h = s(76)
                eq_box = pygame.Rect(start_x, eq_y, inner_w, eq_h)
                eq_cnt = len(player.collected_equipment)
                pygame.draw.rect(surface, (23, 33, 29), eq_box, border_radius=8)
                pygame.draw.rect(surface, C_GOLD if eq_cnt > 0 else (56, 74, 66), eq_box, p(1), border_radius=8)
                pygame.draw.rect(surface, C_GOLD, (eq_box.x + s(2), eq_box.y + s(8), p(3), eq_h - s(16)), border_radius=2)

                self._draw_shadow_text(surface, self.small_font, f"裝備加成 ({eq_cnt} 件)", eq_box.x + s(14), eq_box.y + s(8), C_GOLD)
                bag_txt = f"背包 {player.backpack_count}/{player.backpack_capacity}"
                bag_w = self._get_cached_text(self.micro_font, bag_txt, (167, 243, 208))[0].get_width()
                self._draw_shadow_text(surface, self.micro_font, bag_txt, eq_box.right - bag_w - s(14), eq_box.y + s(10), (167, 243, 208))

                pills = _player_eq_pills(player)
                p_gap = s(8)
                pw = (inner_w - s(28) - p_gap * 4) // 5
                for j, (ptxt, pcol) in enumerate(pills):
                    px_p = eq_box.x + s(14) + j * (pw + p_gap)
                    pw_p = (eq_box.right - s(14) - px_p) if j == len(pills) - 1 else pw
                    self._draw_pill_badge(surface, pygame.Rect(px_p, eq_box.y + s(35), pw_p, s(30)), ptxt, pcol, bg_color=(16, 23, 20), border_color=(48, 66, 58), radius=6)
                eq_bottom = eq_y + eq_h

            if toast_text:
                self._draw_shadow_text(
                    surface,
                    self.small_font,
                    toast_text,
                    box.centerx,
                    eq_bottom + s(9),
                    C_GOLD,
                    center=True,
                )
            else:
                self._draw_shadow_text(
                    surface,
                    self.micro_font,
                    "提示：回到營地站在綠框「可升級」踩點上即可自動讀條升級",
                    box.centerx,
                    eq_bottom + s(10),
                    (167, 224, 190),
                    center=True,
                )

            # Clean 2-Tier Button Hierarchy (Primary Row + Uniform Minecraft Stone-Gray Secondary Row)
            row1_y = box.bottom - s(106)
            row2_y = box.bottom - s(54)
            r1_gap = s(12)
            res_w, save_w = s(360), s(220)
            r1_x0 = box.centerx - (res_w + r1_gap + save_w) // 2

            r_resume = pygame.Rect(r1_x0, row1_y, res_w, s(42))
            r_save = pygame.Rect(r1_x0 + res_w + r1_gap, row1_y, save_w, s(42))
            self.modal_buttons["resume"] = r_resume
            self.modal_buttons["save"] = r_save
            self._draw_mc_java_button(surface, r_resume, "繼續遊戲 [P]", mouse_pos, accent=(50, 134, 68), font=self.font)
            self._draw_mc_java_button(surface, r_save, "儲存進度 [F5]", mouse_pos, accent=(46, 94, 120), font=self.font)

            sec_specs = [
                ("settings", "設定..."),
                ("tutorial", "遊戲教學 [H]"),
                ("restart", "重新開始 [R]"),
                ("title", "返回主選單 [T]"),
            ]
            r2_gap = s(10)
            r2_w = (inner_w - r2_gap * 3) // 4
            for idx, (act, text) in enumerate(sec_specs):
                bx = start_x + idx * (r2_w + r2_gap)
                bw_cur = (start_x + inner_w - bx) if idx == len(sec_specs) - 1 else r2_w
                brect = pygame.Rect(bx, row2_y, bw_cur, s(38))
                self.modal_buttons[act] = brect
                self._draw_mc_java_button(surface, brect, text, mouse_pos, font=self.small_font)
            return

        # GAMEOVER (Victory or Defeat) — Unified Deep-Emerald Slate Modal
        box_w, box_h = s(640), s(446)
        box = pygame.Rect(sw // 2 - box_w // 2, max(s(12), (sh - box_h) // 2), box_w, box_h)
        is_win = outcome == "victory"
        accent = C_GOLD if is_win else C_RED_HP
        self._draw_emerald_modal_frame(
            surface,
            box,
            s(88),
            border_color=accent,
            accent_color=accent,
            header_bg=(30, 42, 32) if is_win else (38, 22, 24),
            divider_color=(62, 82, 70) if is_win else (88, 46, 48),
            accent_thickness=4,
        )

        if is_win:
            title = f"聖域大要塞完成！(Lv.{MAX_UPGRADE_LEVEL} 達成)"
            desc = f"於【{diff_cfg.zh_name}】難度打造最高等級營地！可進入無盡守城模式。"
            title_col = C_GOLD
        elif defeat_reason == "furnace":
            title = "營地熔爐已被摧毀！"
            desc = f"於【{diff_cfg.zh_name}】難度被夜間獸潮突破防線摧毀熔爐。"
            title_col = (252, 165, 165)
        else:
            title = "叢林冒險陣亡！"
            desc = (
                f"於【{diff_cfg.zh_name}】難度雙人皆在野外探索時力竭倒下。"
                if player2 is not None
                else f"於【{diff_cfg.zh_name}】難度在野外探索時力竭倒下。"
            )
            title_col = (252, 165, 165)

        self._draw_shadow_text(surface, self.heading_font, title, box.centerx, box.y + s(22), title_col, center=True)
        self._draw_shadow_text(surface, self.small_font, desc, box.centerx, box.y + s(58), C_TEXT_MUTED, center=True)

        stat_cards = [
            ("總積分", f"{score:,}", C_GOLD),
            ("最高夜襲", f"第 {best_wave} 夜", C_SKY_NIGHT),
            ("Boss 討伐", f"{bosses_slain} 隻", (253, 224, 71)),
            ("熔爐等級", f"Lv.{camp.level}/{MAX_UPGRADE_LEVEL}", (251, 146, 60)),
            ("累計木材", f"{camp.total_wood_delivered}", (245, 194, 122)),
            ("累計生肉", f"{camp.total_meat_delivered}", (252, 165, 165)),
        ]
        sw_c, sh_c, sgx, sgy = s(184), s(82), s(14), s(14)
        sx0 = box.centerx - (3 * sw_c + 2 * sgx) // 2
        sy0 = box.y + s(112)
        for idx, (k, v, col) in enumerate(stat_cards):
            ci = idx % 3
            ri = idx // 3
            srect = pygame.Rect(sx0 + ci * (sw_c + sgx), sy0 + ri * (sh_c + sgy), sw_c, sh_c)
            pygame.draw.rect(surface, (25, 35, 31), srect, border_radius=8)
            pygame.draw.rect(surface, (58, 78, 68), srect, p(1), border_radius=8)
            pygame.draw.rect(surface, col, (srect.x + s(14), srect.y + p(1), srect.width - s(28), p(3)), border_radius=2)
            self._draw_shadow_text(surface, self.small_font, k, srect.centerx, srect.y + s(14), C_TEXT_MUTED, center=True)
            self._draw_shadow_text(surface, self.heading_font, v, srect.centerx, srect.y + s(38), col, center=True)

        btn_y = box.bottom - s(70)
        btn_specs = []
        if is_win:
            btn_specs.append(("endless", "無盡模式 [C]", (50, 134, 68)))
            btn_specs.append(("restart", "重新挑戰 [R]", (158, 102, 28)))
            btn_specs.append(("title", "返回主選單 [T]", None))
        else:
            btn_specs.append(("restart", "重新挑戰 [R]", (50, 134, 68)))
            btn_specs.append(("title", "返回主選單 [T]", None))

        bw = s(184) if len(btn_specs) == 3 else s(236)
        bh, bgap = s(46), s(14)
        b_total = len(btn_specs) * bw + (len(btn_specs) - 1) * bgap
        bx0 = box.centerx - b_total // 2
        for idx, (act, text, btn_acc) in enumerate(btn_specs):
            brect = pygame.Rect(bx0 + idx * (bw + bgap), btn_y, bw, bh)
            self.modal_buttons[act] = brect
            self._draw_mc_java_button(surface, brect, text, mouse_pos, accent=btn_acc, font=self.font)
