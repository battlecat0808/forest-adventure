"""Camp Furnace hub, 8 Lv.10 radial 2D-icon upgrade pads, expandable perimeter Walls/Towers, and Mercenary pads."""

import math
from typing import Dict, List, Optional, Sequence, Tuple

import pygame

from .defense import ArrowTower, WallSegment
from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    C_GOLD,
    C_PANEL_BORDER,
    C_WHITE,
    HERO_CLASSES,
    HERO_CLASS_ORDER,
    MAX_UPGRADE_LEVEL,
    UPGRADE_TABLES,
    can_upgrade_facility,
    draw_resource_cost_row,
    get_camp_courtyard_radius,
    get_lumberjack_hire_cost,
    get_max_lumberjacks,
    get_mercenary_hire_cost,
    get_tower_stats,
    get_unload_config,
    get_unlocked_mercenary_slots,
    get_upgrade_config,
    get_wall_segment_count,
    load_facility_icon,
)


PAD_LAYOUT_KEYS: Tuple[Tuple[str, str], ...] = (
    ("furnace", "營地熔爐"),
    ("wall", "圍牆防禦"),
    ("tower", "箭塔防線"),
    ("weapon", "武器鋪"),
    ("armor", "防具鋪"),
    ("backpack", "背包擴充"),
    ("boots", "移動速度"),
    ("boost", "體力回復"),
)


class UpgradePad:
    """Physical radial facility pad inside Camp featuring 2D artwork, Furnace gating, and dwell-to-upgrade."""

    _DIM_ICON_CACHE: Dict[Tuple[str, int], pygame.Surface] = {}
    _DIM_ICON_CACHE_MAX_SIZE: int = 32

    @classmethod
    def _get_dim_icon(cls, key: str, icon: pygame.Surface, size: int = 52) -> pygame.Surface:
        cache_key = (key, size)
        dim = cls._DIM_ICON_CACHE.get(cache_key)
        if dim is None:
            if len(cls._DIM_ICON_CACHE) >= cls._DIM_ICON_CACHE_MAX_SIZE:
                cls._DIM_ICON_CACHE.clear()
            dim = icon.copy()
            dim.set_alpha(120)
            cls._DIM_ICON_CACHE[cache_key] = dim
        return dim

    def __init__(self, key: str, zh_title: str, angle: float, orbit_radius: float) -> None:
        self.key = key
        self.zh_title = zh_title
        self.angle = angle
        self.x: float = CAMP_CENTER_X + math.cos(angle) * orbit_radius
        self.y: float = CAMP_CENTER_Y + math.sin(angle) * orbit_radius
        self.radius: float = 42.0
        self.dwell_timer: float = 0.0
        self.dwell_required: float = 0.72
        self.cool_timer: float = 0.0

    def reposition(self, orbit_radius: float) -> None:
        self.x = CAMP_CENTER_X + math.cos(self.angle) * orbit_radius
        self.y = CAMP_CENTER_Y + math.sin(self.angle) * orbit_radius

    def current_level(self, player, camp: "Camp") -> int:
        if self.key == "furnace":
            return camp.level
        if self.key == "wall":
            return camp.wall_level
        if self.key == "tower":
            return camp.tower_level
        if self.key == "weapon":
            return player.weapon_level
        if self.key == "armor":
            return player.armor_level
        if self.key == "backpack":
            return player.backpack_level
        if self.key == "boots":
            return player.boots_level
        return player.boost_level

    def update(self, dt: float, player, camp: "Camp") -> Optional[Tuple[str, int, str]]:
        self.cool_timer = max(0.0, self.cool_timer - dt)
        cur_lvl = self.current_level(player, camp)
        cfg = get_upgrade_config(self.key, cur_lvl)
        gate_open = can_upgrade_facility(self.key, cur_lvl, camp.level)
        if cfg is None or not gate_open or self.cool_timer > 0.0:
            self.dwell_timer = 0.0
            return None

        _, w_cost, m_cost, _, label = cfg
        inside = math.hypot(player.x - self.x, player.y - self.y) <= self.radius + player.radius * 0.45
        if inside and camp.wood >= w_cost and camp.meat >= m_cost:
            self.dwell_timer += dt
            if self.dwell_timer >= self.dwell_required:
                self.dwell_timer = 0.0
                self.cool_timer = 0.9
                camp.wood -= w_cost
                camp.meat -= m_cost
                new_lvl = self._apply_upgrade(player, camp)
                return (self.key, new_lvl, label)
        else:
            self.dwell_timer = max(0.0, self.dwell_timer - dt * 2.5)
        return None

    def _apply_upgrade(self, player, camp: "Camp") -> int:
        if self.key == "furnace":
            prev_max = camp.furnace_max_hp
            camp.level += 1
            camp.furnace_hp = min(camp.furnace_max_hp, camp.furnace_hp + (camp.furnace_max_hp - prev_max) + 120.0)
            camp.layout_pads()
            camp.rebuild_defenses(full_heal=False)
            return camp.level
        if self.key == "wall":
            camp.wall_level += 1
            camp.rebuild_defenses(full_heal=True)
            return camp.wall_level
        if self.key == "tower":
            camp.tower_level += 1
            camp.rebuild_defenses(full_heal=True)
            return camp.tower_level
        if self.key == "weapon":
            player.weapon_level += 1
            return player.weapon_level
        if self.key == "armor":
            player.armor_level += 1
            player.heal(24.0)
            return player.armor_level
        if self.key == "backpack":
            player.backpack_level += 1
            return player.backpack_level
        if self.key == "boots":
            player.boots_level += 1
            return player.boots_level
        player.boost_level += 1
        return player.boost_level

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        small_font: pygame.font.Font,
        player,
        camp: "Camp",
        cam_x: float,
        cam_y: float,
        elapsed: float = 0.0,
    ) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        cur_lvl = self.current_level(player, camp)
        cfg = get_upgrade_config(self.key, cur_lvl)
        gate_open = can_upgrade_facility(self.key, cur_lvl, camp.level)
        affordable = gate_open and cfg is not None and camp.wood >= cfg[1] and camp.meat >= cfg[2]

        card_w, card_h = 96, 104
        x0 = sx - card_w // 2
        y0 = sy - card_h // 2

        if not gate_open and cfg is not None:
            bg = (20, 24, 28)
            border = (120, 62, 22)
        elif cfg is None:
            bg = (24, 34, 24)
            border = C_GOLD
        elif affordable:
            bg = (18, 52, 34)
            pulse = 0.5 + 0.5 * math.sin(elapsed * 8.0)
            border = (
                int(52 + 193 * pulse),
                int(211 + 40 * pulse),
                int(140 - 40 * pulse),
            )
        else:
            bg = (20, 28, 24)
            border = (86, 100, 116)

        pygame.draw.rect(surface, bg, (x0, y0, card_w, card_h), border_radius=12)
        if affordable:
            pulse_w = 4 if math.sin(elapsed * 8.0) > 0.0 else 3
            pygame.draw.rect(surface, border, (x0 - 1, y0 - 1, card_w + 2, card_h + 2), pulse_w, border_radius=13)
        else:
            pygame.draw.rect(surface, border, (x0, y0, card_w, card_h), 2, border_radius=12)

        icon = load_facility_icon(self.key, 52)
        if icon is not None:
            if not gate_open and cfg is not None:
                surface.blit(self._get_dim_icon(self.key, icon, 52), (sx - 26, y0 + 7))
            else:
                surface.blit(icon, (sx - 26, y0 + 7))
        pygame.draw.rect(surface, border if affordable else (160, 175, 165), (sx - 26, y0 + 7, 52, 52), 1, border_radius=8)

        if self.dwell_timer > 0.0:
            ratio = min(1.0, self.dwell_timer / self.dwell_required)
            pygame.draw.rect(surface, (16, 26, 20), (sx - 38, y0 + card_h - 8, 76, 5), border_radius=2)
            pygame.draw.rect(surface, (52, 211, 153), (sx - 38, y0 + card_h - 8, int(76 * ratio), 5), border_radius=2)

        lvl_txt = small_font.render(f"{self.zh_title} {cur_lvl}/{MAX_UPGRADE_LEVEL}", True, C_WHITE)
        surface.blit(lvl_txt, (sx - lvl_txt.get_width() // 2, y0 + 62))
        if cfg is None:
            max_txt = small_font.render("MAX", True, C_GOLD)
            surface.blit(max_txt, (sx - max_txt.get_width() // 2, y0 + 81))
        elif not gate_open:
            lock_txt = small_font.render(f"需熔爐 Lv.{cur_lvl + 1}", True, (251, 191, 36))
            surface.blit(lock_txt, (sx - lock_txt.get_width() // 2, y0 + 81))
        else:
            w_ok = camp.wood >= cfg[1]
            m_ok = camp.meat >= cfg[2]
            w_col = (134, 239, 172) if w_ok else (248, 113, 113)
            m_col = (134, 239, 172) if m_ok else (248, 113, 113)
            draw_resource_cost_row(surface, small_font, sx, y0 + 88, cfg[1], cfg[2], w_col, m_col)


class MercPad:
    """Hiring pad inside Camp to recruit unselected hero classes as nights pass."""

    def __init__(self, slot_index: int, x: float, y: float) -> None:
        self.slot_index = slot_index
        self.x = x
        self.y = y
        self.dwell_timer: float = 0.0

    def update(
        self,
        dt: float,
        player,
        camp: "Camp",
        night_wave: int,
        excluded_classes: Optional[Sequence[str]] = None,
    ) -> Optional[str]:
        unlocked = get_unlocked_mercenary_slots(night_wave)
        excluded = set(excluded_classes) if excluded_classes is not None else {player.hero_class}
        available = [c for c in HERO_CLASS_ORDER if c not in excluded and c not in camp.hired_mercenaries]
        if len(camp.hired_mercenaries) >= unlocked or self.slot_index >= len(available):
            self.dwell_timer = 0.0
            return None
        w_cost, m_cost = get_mercenary_hire_cost(len(camp.hired_mercenaries))
        if (
            math.hypot(player.x - self.x, player.y - self.y) <= 36.0
            and camp.wood >= w_cost
            and camp.meat >= m_cost
        ):
            self.dwell_timer += dt
            if self.dwell_timer >= 0.7:
                self.dwell_timer = 0.0
                camp.wood -= w_cost
                camp.meat -= m_cost
                target_cls = available[self.slot_index]
                camp.hired_mercenaries.append(target_cls)
                return target_cls
        else:
            self.dwell_timer = max(0.0, self.dwell_timer - dt * 2.5)
        return None


class LumberjackPad:
    """Hiring pad inside Camp to recruit daytime LumberjackWorkers."""

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
        self.dwell_timer: float = 0.0

    def update(self, dt: float, player, camp: "Camp") -> bool:
        max_cap = get_max_lumberjacks(camp.level)
        if camp.hired_lumberjacks >= max_cap:
            self.dwell_timer = 0.0
            return False
        w_cost, m_cost = get_lumberjack_hire_cost(camp.hired_lumberjacks)
        if (
            math.hypot(player.x - self.x, player.y - self.y) <= 38.0
            and camp.wood >= w_cost
            and camp.meat >= m_cost
        ):
            self.dwell_timer += dt
            if self.dwell_timer >= 0.65:
                self.dwell_timer = 0.0
                camp.wood -= w_cost
                camp.meat -= m_cost
                camp.hired_lumberjacks += 1
                return True
        else:
            self.dwell_timer = max(0.0, self.dwell_timer - dt * 2.5)
        return False


class Camp:
    """Central Camp Furnace hearth, expandable perimeter walls & arrow towers, and 8 radial facility pads."""

    def __init__(self) -> None:
        self.x: float = float(CAMP_CENTER_X)
        self.y: float = float(CAMP_CENTER_Y)
        self.level: int = 1
        self.wall_level: int = 1
        self.tower_level: int = 1
        self.furnace_hp: float = float(UPGRADE_TABLES["furnace"][0][3])

        self.wood: int = 0
        self.meat: int = 0
        self.total_wood_delivered: int = 0
        self.total_meat_delivered: int = 0

        self.unload_timer: float = 0.0
        self._unload_timers: Dict[int, float] = {}
        self.hired_mercenaries: List[str] = []
        self.hired_lumberjacks: int = 0
        self.walls: List[WallSegment] = []
        self.towers: List[ArrowTower] = []

        self.pads: List[UpgradePad] = []
        for idx, (key, title) in enumerate(PAD_LAYOUT_KEYS):
            angle = -math.pi * 0.5 + (idx / len(PAD_LAYOUT_KEYS)) * math.tau
            self.pads.append(UpgradePad(key, title, angle, 152.0))

        self.merc_pads: List[MercPad] = [
            MercPad(0, self.x - 84.0, self.y - 34.0),
            MercPad(1, self.x + 84.0, self.y - 34.0),
        ]
        self.lumberjack_pad: LumberjackPad = LumberjackPad(self.x, self.y + 84.0)
        self.layout_pads()

    @property
    def courtyard_radius(self) -> float:
        return get_camp_courtyard_radius(self.level)

    @property
    def perimeter_radius(self) -> float:
        return self.courtyard_radius

    @property
    def unload_radius(self) -> float:
        return max(92.0, self.courtyard_radius * 0.42)

    @property
    def furnace_max_hp(self) -> float:
        return float(UPGRADE_TABLES["furnace"][min(self.level, MAX_UPGRADE_LEVEL) - 1][3])

    @property
    def is_victory(self) -> bool:
        return self.level >= MAX_UPGRADE_LEVEL

    def layout_pads(self) -> None:
        orbit = max(172.0, self.courtyard_radius * 0.75)
        for pad in self.pads:
            pad.reposition(orbit)
        mr_x = max(84.0, self.courtyard_radius * 0.36)
        mr_y = max(32.0, self.courtyard_radius * 0.14)
        self.merc_pads[0].x, self.merc_pads[0].y = self.x - mr_x, self.y - mr_y
        self.merc_pads[1].x, self.merc_pads[1].y = self.x + mr_x, self.y - mr_y
        self.lumberjack_pad.x = self.x
        self.lumberjack_pad.y = self.y + max(82.0, self.courtyard_radius * 0.36)

    def rebuild_defenses(self, full_heal: bool = True) -> None:
        seg_count = get_wall_segment_count(self.wall_level)
        wall_hp = float(UPGRADE_TABLES["wall"][min(self.wall_level, MAX_UPGRADE_LEVEL) - 1][3])
        if seg_count <= 0 or wall_hp <= 0.0:
            self.walls = []
        elif len(self.walls) != seg_count or full_heal:
            self.walls = [
                WallSegment((i / seg_count) * math.tau, self.perimeter_radius, wall_hp, self.wall_level)
                for i in range(seg_count)
            ]
        else:
            for w in self.walls:
                w.reposition(self.perimeter_radius)
                w.max_hp = wall_hp

        t_stats = get_tower_stats(self.tower_level)
        t_count = int(t_stats["count"])
        if t_count <= 0:
            self.towers = []
        elif len(self.towers) != t_count or full_heal:
            self.towers = [
                ArrowTower((i / t_count) * math.tau + 0.2, self.perimeter_radius - 16.0, self.tower_level)
                for i in range(t_count)
            ]
        else:
            for t in self.towers:
                t.reposition(self.perimeter_radius - 16.0)

    def repair_structures(self, dt: float, is_day: bool) -> None:
        if not is_day:
            return
        self.furnace_hp = min(self.furnace_max_hp, self.furnace_hp + 8.0 * dt)
        for w in self.walls:
            if w.alive and w.hp < w.max_hp:
                w.repair(6.0 * dt)
            elif not w.alive:
                w.repair(4.0 * dt)
        for t in self.towers:
            if t.alive and t.hp < t.max_hp:
                t.repair(5.0 * dt)
            elif not t.alive:
                t.repair(3.5 * dt)

    def damage_furnace(self, amount: float) -> bool:
        self.furnace_hp = max(0.0, self.furnace_hp - amount)
        return self.furnace_hp <= 0.0

    def update_unloading(self, dt: float, player) -> Optional[Tuple[int, int]]:
        pid = int(getattr(player, "player_id", 1))
        if math.hypot(player.x - self.x, player.y - self.y) <= self.unload_radius and player.backpack_count > 0:
            interval, batch_size = get_unload_config(player.backpack_level)
            timer = self._unload_timers.get(pid, 0.0) + dt
            if timer >= interval:
                self._unload_timers[pid] = 0.0
                if pid == 1:
                    self.unload_timer = 0.0
                wood_cnt = 0
                meat_cnt = 0
                for _ in range(batch_size):
                    item = player.pop_from_backpack()
                    if item is None:
                        break
                    if item == "wood":
                        self.wood += 1
                        self.total_wood_delivered += 1
                        wood_cnt += 1
                    elif item == "meat":
                        self.meat += 1
                        self.total_meat_delivered += 1
                        meat_cnt += 1
                if wood_cnt > 0 or meat_cnt > 0:
                    return (wood_cnt, meat_cnt)
            else:
                self._unload_timers[pid] = timer
                if pid == 1:
                    self.unload_timer = timer
        else:
            self._unload_timers[pid] = 0.0
            if pid == 1:
                self.unload_timer = 0.0
        return None

    def to_dict(self) -> Dict[str, object]:
        return {
            "level": self.level,
            "wall_level": self.wall_level,
            "tower_level": self.tower_level,
            "furnace_hp": round(self.furnace_hp, 1),
            "wood": self.wood,
            "meat": self.meat,
            "total_wood_delivered": self.total_wood_delivered,
            "total_meat_delivered": self.total_meat_delivered,
            "hired_mercenaries": list(self.hired_mercenaries),
            "hired_lumberjacks": self.hired_lumberjacks,
        }

    def load_dict(self, data: Dict[str, object]) -> None:
        self.level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("level", 1))))
        self.wall_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("wall_level", 1))))
        self.tower_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("tower_level", 1))))
        self.wood = int(data.get("wood", 0))
        self.meat = int(data.get("meat", 0))
        self.total_wood_delivered = int(data.get("total_wood_delivered", 0))
        self.total_meat_delivered = int(data.get("total_meat_delivered", 0))
        self.hired_mercenaries = list(data.get("hired_mercenaries", []))
        self.hired_lumberjacks = min(get_max_lumberjacks(self.level), int(data.get("hired_lumberjacks", 0)))
        self.layout_pads()
        self.rebuild_defenses(full_heal=True)
        self.furnace_hp = min(self.furnace_max_hp, max(20.0, float(data.get("furnace_hp", self.furnace_max_hp))))

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        small_font: pygame.font.Font,
        player,
        night_wave: int,
        cam_x: float,
        cam_y: float,
        elapsed: float = 0.0,
        excluded_classes: Optional[Sequence[str]] = None,
    ) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        perim = int(self.courtyard_radius)

        # Courtyard stone circle matching Web
        pygame.draw.circle(surface, (94, 89, 81), (sx, sy), perim)
        pygame.draw.circle(surface, (66, 61, 55), (sx, sy), perim, 6)
        pygame.draw.circle(surface, (116, 110, 100), (sx, sy), int(perim * 0.64), 2)

        # Animated dashed amber Unload Zone ring around Furnace Hearth
        unload_r = self.unload_radius
        dash_segs = 28
        offset_ang = -(elapsed * 24.0) / max(1.0, unload_r)
        for i in range(dash_segs):
            a0 = offset_ang + (i / dash_segs) * math.tau
            a1 = offset_ang + ((i + 0.55) / dash_segs) * math.tau
            p0 = (int(sx + math.cos(a0) * unload_r), int(sy + math.sin(a0) * unload_r))
            p1 = (int(sx + math.cos(a1) * unload_r), int(sy + math.sin(a1) * unload_r))
            pygame.draw.line(surface, (245, 158, 11), p0, p1, 3)

        for w in self.walls:
            w.draw(surface, cam_x, cam_y)
        for t in self.towers:
            t.draw(surface, cam_x, cam_y)
        for pad in self.pads:
            pad.draw(surface, font, small_font, player, self, cam_x, cam_y, elapsed)

        # Mercenary hire pads
        unlocked = get_unlocked_mercenary_slots(night_wave)
        excluded = set(excluded_classes) if excluded_classes is not None else {player.hero_class}
        available = [c for c in HERO_CLASS_ORDER if c not in excluded and c not in self.hired_mercenaries]
        if len(self.hired_mercenaries) < unlocked and available:
            mw, mm = get_mercenary_hire_cost(len(self.hired_mercenaries))
            afford_m = self.wood >= mw and self.meat >= mm
            for mp in self.merc_pads:
                if mp.slot_index >= len(available):
                    continue
                m_cls = available[mp.slot_index]
                m_cfg = HERO_CLASSES[m_cls]
                mx, my = int(mp.x - cam_x), int(mp.y - cam_y)
                pygame.draw.rect(surface, (22, 34, 42), (mx - 44, my - 22, 88, 44), border_radius=10)
                pygame.draw.rect(surface, m_cfg.color if afford_m else (100, 116, 139), (mx - 44, my - 22, 88, 44), 2, border_radius=10)
                t1 = small_font.render(f"聘:{m_cfg.zh_name}", True, C_WHITE)
                surface.blit(t1, (mx - t1.get_width() // 2, my - 18))
                draw_resource_cost_row(
                    surface,
                    small_font,
                    mx,
                    my + 7,
                    mw,
                    mm,
                    (125, 211, 252) if afford_m else (148, 163, 184),
                    (253, 164, 175) if afford_m else (148, 163, 184),
                )
                if mp.dwell_timer > 0.0:
                    ratio = min(1.0, mp.dwell_timer / 0.7)
                    pygame.draw.rect(surface, m_cfg.color, (mx - 36, my + 16, int(72 * ratio), 4), border_radius=2)

        # Lumberjack hire pad (below central hearth, clear of furnace text above)
        max_lumb = get_max_lumberjacks(self.level)
        lx, ly = int(self.lumberjack_pad.x - cam_x), int(self.lumberjack_pad.y - cam_y)
        l_full = self.hired_lumberjacks >= max_lumb
        lw, lm = get_lumberjack_hire_cost(self.hired_lumberjacks)
        afford_l = not l_full and self.wood >= lw and self.meat >= lm
        pygame.draw.rect(surface, (28, 36, 22), (lx - 48, ly - 22, 96, 44), border_radius=9)
        pygame.draw.rect(surface, C_GOLD if afford_l else C_PANEL_BORDER, (lx - 48, ly - 22, 96, 44), 2, border_radius=9)
        lt1 = small_font.render(f"聘:伐木工 {self.hired_lumberjacks}/{max_lumb}", True, (254, 243, 199))
        surface.blit(lt1, (lx - lt1.get_width() // 2, ly - 18))
        if l_full:
            lt2 = small_font.render("已滿額", True, C_GOLD)
            surface.blit(lt2, (lx - lt2.get_width() // 2, ly + 2))
        else:
            draw_resource_cost_row(
                surface,
                small_font,
                lx,
                ly + 7,
                lw,
                lm,
                (253, 230, 138) if afford_l else (168, 162, 158),
                (252, 165, 165) if afford_l else (168, 162, 158),
            )
            if self.lumberjack_pad.dwell_timer > 0.0:
                ratio = min(1.0, self.lumberjack_pad.dwell_timer / 0.65)
                pygame.draw.rect(surface, C_GOLD, (lx - 40, ly + 16, int(80 * ratio), 4), border_radius=2)

        # Central Stone Furnace Hearth (matching Web animated flame + HP above)
        pygame.draw.circle(surface, (68, 64, 60), (sx, sy), 34)
        pygame.draw.circle(surface, (41, 37, 36), (sx, sy), 34, 4)
        pulse = int(18 + math.sin(elapsed * 6.5) * 3.0)
        pygame.draw.circle(surface, (245, 158, 11), (sx, sy), pulse)
        pygame.draw.circle(surface, (254, 240, 138), (sx, sy), max(6, int(pulse * 0.55)))

        fbw = 86
        ratio = max(0.0, self.furnace_hp / max(1.0, self.furnace_max_hp))
        pygame.draw.rect(surface, (15, 23, 19), (sx - fbw // 2 - 1, sy - 56, fbw + 2, 9), border_radius=2)
        pygame.draw.rect(surface, (245, 158, 11) if ratio > 0.35 else (239, 68, 68), (sx - fbw // 2, sy - 55, int(fbw * ratio), 7))
        lv_lbl = small_font.render(f"熔爐 Lv.{self.level}/{MAX_UPGRADE_LEVEL}", True, (254, 243, 199))
        surface.blit(lv_lbl, (sx - lv_lbl.get_width() // 2, sy - 74))
