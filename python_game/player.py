"""Player entity class: 5 Hero Classes, Space Dash i-frames, armor mitigation, Lv.10 stats & visual backpack."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    C_GOLD,
    C_MEAT_RED,
    C_WHITE,
    C_WOOD_BROWN,
    DASH_DURATION,
    DASH_IFRAMES,
    DASH_SPEED,
    HERO_CLASSES,
    MAX_STAMINA,
    MAX_UPGRADE_LEVEL,
    UPGRADE_TABLES,
    get_armor_bonus_hp,
    get_dash_cost_for_boost,
)


class Player:
    """Represents the user-controlled survivor with class stats, skills, upgrades, and visual backpack."""

    def __init__(
        self,
        hero_class: str = "warrior",
        x: float = float(CAMP_CENTER_X + 94),
        y: float = float(CAMP_CENTER_Y + 30),
        player_id: int = 1,
    ) -> None:
        self.player_id: int = player_id
        self.hero_class: str = hero_class if hero_class in HERO_CLASSES else "warrior"
        self.x: float = x
        self.y: float = y
        self.radius: float = 18.0
        self.facing_angle: float = -math.pi * 0.5
        self.preview_angle: float = self.facing_angle
        self.aim_lock_timer: float = 0.0

        self.weapon_level: int = 1
        self.armor_level: int = 1
        self.backpack_level: int = 1
        self.boots_level: int = 1
        self.boost_level: int = 1

        # Wild Equipment Bonuses
        self.bonus_attack_pct: float = 0.0
        self.bonus_max_hp: float = 0.0
        self.bonus_speed_pct: float = 0.0
        self.bonus_armor_pct: float = 0.0
        self.bonus_cdr_pct: float = 0.0
        self.collected_equipment: List[Dict[str, object]] = []

        self.hp: float = self.max_hp
        self.ghost_hp: float = self.hp
        self.invuln_timer: float = 0.0
        self.hit_flash_timer: float = 0.0

        # Dodge Dash & Stamina
        self.stamina: float = MAX_STAMINA
        self.max_stamina: float = MAX_STAMINA
        self.dash_timer: float = 0.0
        self.dash_dx: float = 1.0
        self.dash_dy: float = 0.0
        self.dash_trail: List[Dict[str, float]] = []
        self.dash_bursts: List[Dict[str, float]] = []
        self.dash_sparks: List[Dict[str, float]] = []
        self._dash_glow_cache: Dict[tuple, pygame.Surface] = {}

        # Class Active Skill Timers
        self.skill_cooldown_left: float = 0.0
        self.skill_active_timer: float = 0.0
        self.invisible_timer: float = 0.0
        self.assassin_buff_timer: float = 0.0
        self.tank_buff_timer: float = 0.0
        self.slow_timer: float = 0.0
        self.root_timer: float = 0.0
        self.is_downed: bool = False
        self.revive_progress: float = 0.0
        self.downed_auto_timer: float = 0.0

        self.attack_timer: float = 0.0
        self.swing_visual_timer: float = 0.0
        self.bob_phase: float = 0.0
        self.moving: bool = False
        self.backpack_items: List[str] = []

    @property
    def class_config(self):
        return HERO_CLASSES[self.hero_class]

    @property
    def max_hp(self) -> float:
        return self.class_config.max_hp + get_armor_bonus_hp(self.armor_level) + self.bonus_max_hp

    @property
    def move_speed(self) -> float:
        base = float(UPGRADE_TABLES["boots"][min(self.boots_level, MAX_UPGRADE_LEVEL) - 1][3])
        mult = self.class_config.speed_mult
        if self.assassin_buff_timer > 0.0:
            mult *= 1.45
        if self.slow_timer > 0.0:
            mult *= 0.60
        return base * mult * (1.0 + self.bonus_speed_pct)

    @property
    def attack_damage(self) -> float:
        base = float(UPGRADE_TABLES["weapon"][min(self.weapon_level, MAX_UPGRADE_LEVEL) - 1][3])
        mult = self.class_config.damage_mult
        if self.assassin_buff_timer > 0.0:
            mult *= 1.55
        if self.tank_buff_timer > 0.0:
            mult *= 1.50
        return base * mult * (1.0 + self.bonus_attack_pct)

    @property
    def attack_range(self) -> float:
        return self.class_config.attack_range

    @property
    def attack_cooldown(self) -> float:
        return max(0.16, self.class_config.attack_cooldown - (self.weapon_level - 1) * 0.015)

    @property
    def armor_reduction(self) -> float:
        pct = float(UPGRADE_TABLES["armor"][min(self.armor_level, MAX_UPGRADE_LEVEL) - 1][3]) / 100.0 + self.bonus_armor_pct
        if self.tank_buff_timer > 0.0:
            pct += 0.50
        return min(0.85, pct)

    @property
    def backpack_capacity(self) -> int:
        return int(UPGRADE_TABLES["backpack"][min(self.backpack_level, MAX_UPGRADE_LEVEL) - 1][3])

    @property
    def stamina_regen_rate(self) -> float:
        return float(UPGRADE_TABLES["boost"][min(self.boost_level, MAX_UPGRADE_LEVEL) - 1][3])

    @property
    def dash_stamina_cost(self) -> float:
        return get_dash_cost_for_boost(self.boost_level)

    @property
    def backpack_count(self) -> int:
        return len(self.backpack_items)

    @property
    def is_backpack_full(self) -> bool:
        return self.backpack_count >= self.backpack_capacity

    @property
    def is_dashing(self) -> bool:
        return self.dash_timer > 0.0

    @property
    def is_invisible(self) -> bool:
        return self.invisible_timer > 0.0

    def can_use_skill(self) -> bool:
        return self.skill_cooldown_left <= 0.0

    def get_effective_skill_cooldown(self) -> float:
        cdr = min(0.45, max(0.0, self.bonus_cdr_pct))
        return max(1.0, self.class_config.skill_cooldown * (1.0 - cdr))

    def apply_equipment(self, equip_dict: Dict[str, object]) -> None:
        """Apply a wild chest equipment affix permanently to the player."""
        stat = str(equip_dict.get("stat", ""))
        val = float(equip_dict.get("value", 0.0))
        if stat == "attack_pct":
            self.bonus_attack_pct += val
        elif stat == "max_hp":
            self.bonus_max_hp += val
            self.heal(val)
        elif stat == "speed_pct":
            self.bonus_speed_pct += val
        elif stat == "armor_pct":
            self.bonus_armor_pct += val
        elif stat == "cdr_pct":
            self.bonus_cdr_pct = min(0.45, self.bonus_cdr_pct + val)
        self.collected_equipment.append(dict(equip_dict))

    def on_enemy_killed(self) -> None:
        if self.hero_class == "assassin" and self.skill_cooldown_left > 0.0:
            self.skill_cooldown_left = max(0.0, self.skill_cooldown_left * 0.5)

    def try_dash(self, move_dx: float, move_dy: float) -> bool:
        if self.is_downed or self.dash_timer > 0.0 or self.stamina < self.dash_stamina_cost:
            return False
        self.stamina -= self.dash_stamina_cost
        self.dash_timer = DASH_DURATION
        self.invuln_timer = max(self.invuln_timer, DASH_IFRAMES)
        self.root_timer = 0.0  # Dash breaks free from Root Snare!

        mag = math.hypot(move_dx, move_dy)
        if mag > 0.0:
            self.dash_dx = move_dx / mag
            self.dash_dy = move_dy / mag
        else:
            self.dash_dx = math.cos(self.facing_angle)
            self.dash_dy = math.sin(self.facing_angle)
        self.facing_angle = math.atan2(self.dash_dy, self.dash_dx)
        self.aim_lock_timer = 0.0
        # Origin shockwave ring & directional burst sparks
        self.dash_bursts.append({"x": self.x, "y": self.y, "life": 0.28, "max_life": 0.28})
        for i in range(10):
            ang = self.facing_angle + math.pi + (i - 4.5) * 0.22
            spd = 95.0 + (i % 3) * 55.0
            self.dash_sparks.append({
                "x": self.x - self.dash_dx * 8.0,
                "y": self.y - self.dash_dy * 8.0,
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd,
                "life": 0.26 + (i % 3) * 0.05,
                "max_life": 0.36,
                "r": 2.5 + (i % 2) * 1.2,
            })
        return True

    def add_to_backpack(self, resource_type: str) -> bool:
        if self.is_backpack_full:
            return False
        self.backpack_items.append(resource_type)
        return True

    def pop_from_backpack(self) -> Optional[str]:
        if not self.backpack_items:
            return None
        return self.backpack_items.pop()

    def count_backpack(self) -> Dict[str, int]:
        wood = sum(1 for r in self.backpack_items if r == "wood")
        meat = len(self.backpack_items) - wood
        return {"wood": wood, "meat": meat}

    def heal(self, amount: float) -> None:
        self.hp = min(self.max_hp, self.hp + amount)
        self.ghost_hp = max(self.ghost_hp, self.hp)

    def take_damage(self, amount: float, source_x: float, source_y: float) -> bool:
        if self.is_downed or self.invuln_timer > 0.0 or self.hp <= 0.0:
            return False
        mitigated = max(1.0, amount * (1.0 - self.armor_reduction))
        self.hp = max(0.0, self.hp - mitigated)
        self.invuln_timer = 0.55
        self.hit_flash_timer = 0.20

        dx = self.x - source_x
        dy = self.y - source_y
        dist = math.hypot(dx, dy)
        if dist > 0.0:
            self.x += (dx / dist) * 20.0
            self.y += (dy / dist) * 20.0
        return True

    def update(self, dt: float, move_dx: float, move_dy: float, world_map) -> None:
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.swing_visual_timer = max(0.0, self.swing_visual_timer - dt)
        self.aim_lock_timer = max(0.0, self.aim_lock_timer - dt)
        self.skill_cooldown_left = max(0.0, self.skill_cooldown_left - dt)
        self.skill_active_timer = max(0.0, self.skill_active_timer - dt)
        self.invisible_timer = max(0.0, self.invisible_timer - dt)
        self.assassin_buff_timer = max(0.0, self.assassin_buff_timer - dt)
        self.tank_buff_timer = max(0.0, self.tank_buff_timer - dt)
        self.slow_timer = max(0.0, self.slow_timer - dt)
        self.root_timer = max(0.0, self.root_timer - dt)

        for t in self.dash_trail:
            t["life"] -= dt
        self.dash_trail = [t for t in self.dash_trail if t["life"] > 0.0]

        for b in self.dash_bursts:
            b["life"] -= dt
        self.dash_bursts = [b for b in self.dash_bursts if b["life"] > 0.0]

        for sp in self.dash_sparks:
            sp["life"] -= dt
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            sp["vx"] *= max(0.0, 1.0 - 4.5 * dt)
            sp["vy"] *= max(0.0, 1.0 - 4.5 * dt)
        self.dash_sparks = [sp for sp in self.dash_sparks if sp["life"] > 0.0]

        if self.ghost_hp > self.hp:
            self.ghost_hp = max(self.hp, self.ghost_hp - 36.0 * dt)
        else:
            self.ghost_hp = self.hp

        if self.is_downed:
            self.moving = False
            self.x, self.y = world_map.clamp_position(self.x, self.y, self.radius)
            return

        if self.dash_timer > 0.0:
            self.dash_timer = max(0.0, self.dash_timer - dt)
            self.x += self.dash_dx * DASH_SPEED * dt
            self.y += self.dash_dy * DASH_SPEED * dt
            self.moving = True
            self.dash_trail.append({
                "x": self.x,
                "y": self.y,
                "life": 0.22,
                "max_life": 0.22,
                "angle": self.facing_angle,
            })
            # Spawn trailing stardust sparks along dash path
            perp_x, perp_y = -self.dash_dy, self.dash_dx
            off = math.sin(self.dash_timer * 65.0) * 11.0
            self.dash_sparks.append({
                "x": self.x + perp_x * off,
                "y": self.y + perp_y * off,
                "vx": -self.dash_dx * 65.0 + perp_x * off * 3.0,
                "vy": -self.dash_dy * 65.0 + perp_y * off * 3.0,
                "life": 0.20,
                "max_life": 0.20,
                "r": 2.4,
            })
        else:
            self.stamina = min(self.max_stamina, self.stamina + self.stamina_regen_rate * dt)
            mag = math.hypot(move_dx, move_dy)
            if mag > 0.0 and self.root_timer <= 0.0:
                nx = move_dx / mag
                ny = move_dy / mag
                self.x += nx * self.move_speed * dt
                self.y += ny * self.move_speed * dt
                if self.aim_lock_timer <= 0.0:
                    self.facing_angle = math.atan2(ny, nx)
                self.moving = True
                self.bob_phase += dt * 11.0
            else:
                self.moving = False

        # Smooth shortest-angle interpolation for skill range preview (prevents flicker during strafe-shooting)
        ang_diff = (self.facing_angle - self.preview_angle + math.pi) % math.tau - math.pi
        self.preview_angle += ang_diff * min(1.0, 12.0 * dt)

        self.x, self.y = world_map.clamp_position(self.x, self.y, self.radius)

    def to_dict(self) -> Dict[str, object]:
        return {
            "hero_class": self.hero_class,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "hp": round(self.hp, 1),
            "stamina": round(self.stamina, 1),
            "skill_cooldown_left": round(self.skill_cooldown_left, 2),
            "weapon_level": self.weapon_level,
            "armor_level": self.armor_level,
            "backpack_level": self.backpack_level,
            "boots_level": self.boots_level,
            "boost_level": self.boost_level,
            "backpack_items": list(self.backpack_items),
            "bonus_attack_pct": round(self.bonus_attack_pct, 4),
            "bonus_max_hp": round(self.bonus_max_hp, 2),
            "bonus_speed_pct": round(self.bonus_speed_pct, 4),
            "bonus_armor_pct": round(self.bonus_armor_pct, 4),
            "bonus_cdr_pct": round(self.bonus_cdr_pct, 4),
            "collected_equipment": list(self.collected_equipment),
            "is_downed": self.is_downed,
            "revive_progress": round(self.revive_progress, 3),
            "downed_auto_timer": round(self.downed_auto_timer, 2),
        }

    def load_dict(self, data: Dict[str, object]) -> None:
        cls_key = str(data.get("hero_class", "warrior"))
        self.hero_class = cls_key if cls_key in HERO_CLASSES else "warrior"
        self.x = float(data.get("x", CAMP_CENTER_X))
        self.y = float(data.get("y", CAMP_CENTER_Y + 95))
        self.weapon_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("weapon_level", 1))))
        self.armor_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("armor_level", 1))))
        self.backpack_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("backpack_level", 1))))
        self.boots_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("boots_level", 1))))
        self.boost_level = max(1, min(MAX_UPGRADE_LEVEL, int(data.get("boost_level", 1))))
        self.bonus_attack_pct = float(data.get("bonus_attack_pct", 0.0))
        self.bonus_max_hp = float(data.get("bonus_max_hp", 0.0))
        self.bonus_speed_pct = float(data.get("bonus_speed_pct", 0.0))
        self.bonus_armor_pct = float(data.get("bonus_armor_pct", 0.0))
        self.bonus_cdr_pct = min(0.45, max(0.0, float(data.get("bonus_cdr_pct", 0.0))))
        raw_eq = data.get("collected_equipment", [])
        self.collected_equipment = [dict(e) for e in raw_eq if isinstance(e, dict)] if isinstance(raw_eq, list) else []
        self.is_downed = bool(data.get("is_downed", False))
        self.revive_progress = max(0.0, min(1.0, float(data.get("revive_progress", 0.0)))) if self.is_downed else 0.0
        self.downed_auto_timer = max(0.0, float(data.get("downed_auto_timer", 12.0))) if self.is_downed else 0.0
        if self.is_downed:
            self.hp = 0.0
        else:
            self.hp = min(self.max_hp, max(20.0, float(data.get("hp", self.max_hp))))
        self.ghost_hp = self.hp
        self.stamina = float(data.get("stamina", MAX_STAMINA))
        self.skill_cooldown_left = float(data.get("skill_cooldown_left", 0.0))
        items = list(data.get("backpack_items", []))
        self.backpack_items = items[: self.backpack_capacity]

    def _get_dash_glow(self, radius: int, color: Tuple[int, int, int], alpha: int) -> pygame.Surface:
        q_r = max(4, (radius // 2) * 2)
        q_a = max(12, (alpha // 16) * 16)
        key = (q_r, color[0], color[1], color[2], q_a)
        surf = self._dash_glow_cache.get(key)
        if surf is None:
            if len(self._dash_glow_cache) > 48:
                self._dash_glow_cache.clear()
            surf = pygame.Surface((q_r * 2 + 2, q_r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (color[0], color[1], color[2], q_a), (q_r + 1, q_r + 1), q_r)
            pygame.draw.circle(surf, (224, 252, 255, min(255, q_a + 40)), (q_r + 1, q_r + 1), max(2, int(q_r * 0.55)))
            self._dash_glow_cache[key] = surf
        return surf

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        bob = int(math.sin(self.bob_phase) * 2.5) if self.moving else 0
        cfg = self.class_config
        face_x = math.cos(self.facing_angle)
        face_y = math.sin(self.facing_angle)

        # 1. Refined Dash VFX: Origin shockwave ring + layered afterimages + speed streaks + sparks
        for b in self.dash_bursts:
            bx = int(b["x"] - cam_x)
            by = int(b["y"] - cam_y)
            prog = 1.0 - max(0.0, b["life"] / max(0.01, b["max_life"]))
            rad = int(14 + prog * 30)
            col_ring = (165, 243, 252) if prog < 0.5 else (56, 189, 248)
            pygame.draw.circle(surface, col_ring, (bx, by), rad, max(1, int(4 * (1.0 - prog))))
            if prog < 0.65:
                pygame.draw.circle(surface, (240, 253, 255), (bx, by), max(4, int(rad * 0.65)), 1)

        for idx, tr in enumerate(self.dash_trail):
            tx = int(tr["x"] - cam_x)
            ty = int(tr["y"] - cam_y)
            ratio = max(0.0, tr["life"] / max(0.01, tr.get("max_life", 0.22)))
            rad = max(5, int(self.radius * (0.45 + 0.55 * ratio)))
            glow = self._get_dash_glow(rad, (34, 211, 238), int(145 * ratio))
            surface.blit(glow, (tx - rad - 1, ty - rad - 1))
            if idx > 0:
                prev = self.dash_trail[idx - 1]
                px0, py0 = int(prev["x"] - cam_x), int(prev["y"] - cam_y)
                pygame.draw.line(surface, (165, 243, 252), (px0, py0), (tx, ty), max(1, int(4 * ratio)))

        for sp in self.dash_sparks:
            spx = int(sp["x"] - cam_x)
            spy = int(sp["y"] - cam_y)
            ratio = max(0.0, sp["life"] / max(0.01, sp["max_life"]))
            sr = max(1, int(sp["r"] * ratio))
            sp_col = (240, 253, 255) if ratio > 0.55 else (34, 211, 238)
            pygame.draw.circle(surface, sp_col, (spx, spy), sr)

        if self.is_dashing:
            # Crisp aerodynamic speed streaks behind hero during active dash
            perp_x, perp_y = -self.dash_dy, self.dash_dx
            for side in (-11.0, 0.0, 11.0):
                length = 34.0 if side == 0.0 else 24.0
                x0 = int(sx + perp_x * side)
                y0 = int(sy + bob + perp_y * side)
                x1 = int(x0 - self.dash_dx * length)
                y1 = int(y0 - self.dash_dy * length)
                pygame.draw.line(surface, (207, 250, 254) if side == 0.0 else (56, 189, 248), (x0, y0), (x1, y1), 3 if side == 0.0 else 2)
            # Crisp invulnerability aura ring
            pygame.draw.circle(surface, (165, 243, 252), (sx, sy + bob), int(self.radius + 6), 2)

        if self.tank_buff_timer > 0.0:
            pygame.draw.circle(surface, (56, 189, 248), (sx, sy + bob), int(self.radius + 12), 3)
            pygame.draw.circle(surface, (186, 230, 253), (sx, sy + bob), int(self.radius + 16), 1)
        elif self.assassin_buff_timer > 0.0:
            pygame.draw.circle(surface, (244, 63, 94), (sx, sy + bob), int(self.radius + 10), 3)

        if self.slow_timer > 0.0:
            pygame.draw.circle(surface, (125, 211, 252), (sx, sy + bob), int(self.radius + 7), 2)
        if self.root_timer > 0.0:
            pygame.draw.circle(surface, (192, 132, 252), (sx, sy + 6), int(self.radius + 5), 3)
            pygame.draw.line(surface, (134, 25, 143), (sx - 16, sy + 12), (sx + 16, sy - 2), 3)
            pygame.draw.line(surface, (134, 25, 143), (sx + 16, sy + 12), (sx - 16, sy - 2), 3)
        if self.is_downed:
            pygame.draw.circle(surface, (239, 68, 68), (sx, sy), int(self.radius + 9), 2)
            if self.revive_progress > 0.0:
                bw_r = 44
                pygame.draw.rect(surface, (15, 23, 19), (sx - bw_r // 2, sy - 34, bw_r, 6), border_radius=2)
                pygame.draw.rect(surface, (74, 222, 128), (sx - bw_r // 2, sy - 34, int(bw_r * min(1.0, self.revive_progress)), 6), border_radius=2)

        # 2. Soft Ground Shadow
        pygame.draw.ellipse(surface, (12, 22, 16), (sx - 19, sy + 11, 38, 12))

        # 3. Flowing Cloak / Scarf behind character
        cloak_col = (
            (185, 28, 28) if self.hero_class == "warrior"
            else ((21, 128, 61) if self.hero_class == "archer"
                  else ((107, 33, 168) if self.hero_class == "mage"
                        else ((159, 18, 57) if self.hero_class == "assassin" else (3, 105, 161))))
        )
        sway = math.sin(self.bob_phase * 0.9) * (4.0 if self.moving else 1.2)
        cx_back = sx - face_x * 16.0 - face_y * sway
        cy_back = sy + bob - face_y * 16.0 + face_x * sway
        px_c, py_c = -face_y * 10.0, face_x * 10.0
        cloak_pts = [
            (int(sx + px_c * 0.7), int(sy + bob + py_c * 0.7)),
            (int(sx - px_c * 0.7), int(sy + bob - py_c * 0.7)),
            (int(cx_back - px_c * 0.95), int(cy_back - py_c * 0.95)),
            (int(cx_back + px_c * 0.95), int(cy_back + py_c * 0.95)),
        ]
        pygame.draw.polygon(surface, cloak_col, cloak_pts)
        pygame.draw.polygon(surface, (18, 24, 22), cloak_pts, 1)

        # 4. Class-Specific Detailed Weapons & Multi-Layered Slash Arc
        wep_angle = self.facing_angle
        if self.swing_visual_timer > 0.0:
            p = 1.0 - self.swing_visual_timer / 0.16
            wep_angle += -0.95 + p * 2.05
            if not cfg.is_ranged:
                a_start = -max(self.facing_angle - 0.88, wep_angle)
                a_end = -min(self.facing_angle - 0.88, wep_angle)
                pygame.draw.arc(surface, (254, 240, 138), pygame.Rect(sx - 38, sy + bob - 38, 76, 76), a_start, a_end, 5)
                pygame.draw.arc(surface, (255, 255, 255), pygame.Rect(sx - 33, sy + bob - 33, 66, 66), a_start, a_end, 2)

        wc, ws = math.cos(wep_angle), math.sin(wep_angle)
        wpx, wpy = -ws, wc
        if self.hero_class == "mage":
            # Arcane Staff with glowing floating crystal
            hx, hy = int(sx + wc * 28), int(sy + bob + ws * 28)
            pygame.draw.line(surface, (124, 58, 237), (int(sx + wc * 8), int(sy + bob + ws * 8)), (hx, hy), 4)
            pygame.draw.circle(surface, (192, 132, 252), (hx, hy), 9)
            pygame.draw.circle(surface, (245, 208, 254), (hx, hy), 5)
            pygame.draw.circle(surface, (255, 255, 255), (hx - 2, hy - 2), 2)
        elif self.hero_class == "archer":
            # Curved Elven Longbow + nocked glowing arrow
            bx, by = int(sx + wc * 18), int(sy + bob + ws * 18)
            bow_top = (int(bx + wpx * 14 - wc * 5), int(by + wpy * 14 - ws * 5))
            bow_bot = (int(bx - wpx * 14 - wc * 5), int(by - wpy * 14 - ws * 5))
            bow_mid = (int(bx + wc * 6), int(by + ws * 6))
            pygame.draw.line(surface, (226, 232, 240), bow_top, bow_bot, 1)
            pygame.draw.lines(surface, (161, 98, 42), False, [bow_top, bow_mid, bow_bot], 4)
            arr_tip = (int(sx + wc * 30), int(sy + bob + ws * 30))
            pygame.draw.line(surface, (134, 239, 172), (int(sx + wc * 8), int(sy + bob + ws * 8)), arr_tip, 2)
            pygame.draw.circle(surface, (240, 253, 244), arr_tip, 3)
        elif self.hero_class == "warrior":
            # Broadsword with golden crossguard & gleaming blade
            blade_col = (253, 224, 71) if self.weapon_level >= 4 else (226, 232, 240)
            hilt = (int(sx + wc * 12), int(sy + bob + ws * 12))
            tip = (int(sx + wc * 34), int(sy + bob + ws * 34))
            g1 = (int(hilt[0] + wpx * 7), int(hilt[1] + wpy * 7))
            g2 = (int(hilt[0] - wpx * 7), int(hilt[1] - wpy * 7))
            b_pts = [
                (int(hilt[0] + wpx * 3.5), int(hilt[1] + wpy * 3.5)),
                tip,
                (int(hilt[0] - wpx * 3.5), int(hilt[1] - wpy * 3.5)),
            ]
            pygame.draw.polygon(surface, blade_col, b_pts)
            pygame.draw.polygon(surface, (51, 65, 85), b_pts, 1)
            pygame.draw.line(surface, C_GOLD, g1, g2, 3)
        elif self.hero_class == "assassin":
            # Dual curved shadow daggers
            for side in (-1, 1):
                da = wep_angle + side * 0.42
                dc, ds = math.cos(da), math.sin(da)
                d_base = (int(sx + dc * 12), int(sy + bob + ds * 12))
                d_tip = (int(sx + dc * 28), int(sy + bob + ds * 28))
                pygame.draw.line(surface, (253, 164, 175), d_base, d_tip, 3)
                pygame.draw.circle(surface, (255, 255, 255), d_tip, 2)
        else:
            # Tank: Heavy Tower Shield + War Hammer
            sh_x, sh_y = int(sx + wc * 17 + wpx * 6), int(sy + bob + ws * 17 + wpy * 6)
            pygame.draw.circle(surface, (30, 64, 175), (sh_x, sh_y), 11)
            pygame.draw.circle(surface, (147, 197, 253), (sh_x, sh_y), 11, 2)
            pygame.draw.circle(surface, C_GOLD, (sh_x, sh_y), 4)
            hx, hy = int(sx + wc * 26 - wpx * 7), int(sy + bob + ws * 26 - wpy * 7)
            pygame.draw.line(surface, (148, 163, 184), (sx, sy + bob), (hx, hy), 4)
            pygame.draw.circle(surface, (203, 213, 225), (hx, hy), 6)

        # 5. Detailed Hero Body, Shoulder Pauldrons, Face, Eyes & Class Headgear
        if self.hit_flash_timer > 0.0:
            body_col = (255, 255, 255)
        elif self.is_invisible:
            body_col = (100, 116, 139)
        elif self.is_dashing:
            body_col = (165, 243, 252)
        else:
            body_col = cfg.color

        r_int = int(self.radius)
        # Body torso with subtle highlight
        pygame.draw.circle(surface, body_col, (sx, sy + bob), r_int)
        hi_col = (min(255, body_col[0] + 38), min(255, body_col[1] + 38), min(255, body_col[2] + 38))
        pygame.draw.circle(surface, hi_col, (sx - 4, sy + bob - 4), max(4, r_int - 7))
        pygame.draw.circle(surface, (18, 24, 22), (sx, sy + bob), r_int, 2)

        # Face & directional eyes
        face_cy = sy + bob - 5
        pygame.draw.circle(surface, (248, 218, 190), (sx, face_cy), 9)
        pygame.draw.circle(surface, (58, 42, 34), (sx, face_cy), 9, 1)
        ex_off = int(face_x * 2.5)
        ey_off = int(face_y * 1.5)
        eye_col = (225, 29, 72) if self.hero_class == "assassin" else (15, 23, 42)
        pygame.draw.circle(surface, eye_col, (sx - 3 + ex_off, face_cy + ey_off), 2)
        pygame.draw.circle(surface, eye_col, (sx + 3 + ex_off, face_cy + ey_off), 2)

        # Class-specific headgear
        if self.hero_class == "mage":
            # Pointed Wizard Hat with golden band
            pygame.draw.ellipse(surface, (88, 28, 135), (sx - 15, face_cy - 12, 30, 8))
            hat_pts = [(sx - 10, face_cy - 8), (sx + 2, face_cy - 24), (sx + 10, face_cy - 8)]
            pygame.draw.polygon(surface, (107, 33, 168), hat_pts)
            pygame.draw.polygon(surface, (30, 14, 48), hat_pts, 1)
            pygame.draw.line(surface, C_GOLD, (sx - 9, face_cy - 9), (sx + 9, face_cy - 9), 2)
        elif self.hero_class == "archer":
            # Forest Ranger Hood + feather
            hood_pts = [(sx - 11, face_cy - 4), (sx, face_cy - 17), (sx + 11, face_cy - 4)]
            pygame.draw.polygon(surface, (21, 128, 61), hood_pts)
            pygame.draw.polygon(surface, (14, 52, 28), hood_pts, 1)
            pygame.draw.line(surface, (250, 204, 21), (sx + 5, face_cy - 11), (sx + 12, face_cy - 20), 2)
        elif self.hero_class == "warrior":
            # Horned Warrior Helm
            pygame.draw.arc(surface, (217, 119, 6), pygame.Rect(sx - 10, face_cy - 13, 20, 14), 0.0, math.pi, 4)
            pygame.draw.polygon(surface, (248, 250, 252), [(sx - 9, face_cy - 8), (sx - 15, face_cy - 16), (sx - 6, face_cy - 12)])
            pygame.draw.polygon(surface, (248, 250, 252), [(sx + 9, face_cy - 8), (sx + 15, face_cy - 16), (sx + 6, face_cy - 12)])
        elif self.hero_class == "assassin":
            # Crimson Ninja Headband with fluttering tails
            pygame.draw.rect(surface, (159, 18, 57), (sx - 10, face_cy - 10, 20, 5), border_radius=2)
            pygame.draw.rect(surface, (30, 24, 34), (sx - 9, face_cy + 1, 18, 5), border_radius=2)
            pygame.draw.line(surface, (225, 29, 72), (sx - 9, face_cy - 8), (sx - 16, face_cy - 4 + int(sway)), 2)
        else:
            # Tank: Heavy Knight Visor Helm
            pygame.draw.rect(surface, (71, 85, 105), (sx - 10, face_cy - 13, 20, 10), border_radius=4)
            pygame.draw.rect(surface, (186, 230, 253), (sx - 6, face_cy - 9, 12, 3))
            pygame.draw.line(surface, C_GOLD, (sx, face_cy - 15), (sx, face_cy - 5), 2)

        # 6. Visual Backpack Resource Stack above head
        for idx, item in enumerate(self.backpack_items[:12]):
            stack_y = sy - 30 - idx * 5 + bob
            if item == "wood":
                pygame.draw.rect(surface, C_WOOD_BROWN, (sx - 10, stack_y, 20, 5), border_radius=2)
                pygame.draw.rect(surface, (111, 68, 31), (sx - 10, stack_y, 20, 5), 1, border_radius=2)
            else:
                pygame.draw.rect(surface, C_MEAT_RED, (sx - 9, stack_y, 18, 5), border_radius=2)
                pygame.draw.rect(surface, (127, 29, 29), (sx - 9, stack_y, 18, 5), 1, border_radius=2)

        if self.hp < self.max_hp:
            bw = 46
            bx = sx - bw // 2
            by = sy + 26
            pygame.draw.rect(surface, (15, 23, 19), (bx - 1, by - 1, bw + 2, 8), border_radius=3)
            pygame.draw.rect(surface, (245, 158, 11), (bx, by, int(bw * max(0.0, self.ghost_hp / max(1.0, self.max_hp))), 6))
            pygame.draw.rect(
                surface,
                (34, 197, 94) if self.hp > self.max_hp * 0.35 else (239, 68, 68),
                (bx, by, int(bw * max(0.0, self.hp / max(1.0, self.max_hp))), 6),
            )
