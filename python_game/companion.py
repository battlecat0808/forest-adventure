"""Mercenary companions (post-combat looting) and Lumberjack workers with Camp recovery & unlocked-ring limits."""

import math
from typing import List, Optional, Tuple

import pygame

from .defense import Projectile
from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    COMPANION_HEAL_PCT_PER_SEC,
    HERO_CLASSES,
    LUMBERJACK_CARGO_CAPACITY,
    MERCENARY_CARGO_CAPACITY,
    UPGRADE_TABLES,
    clamp_circular_position,
    get_armor_bonus_hp,
)


def _deposit_cargo_to_camp(cargo: List[str], camp) -> Tuple[int, int]:
    wood = sum(1 for item in cargo if item == "wood")
    meat = len(cargo) - wood
    cargo.clear()
    if wood > 0 or meat > 0:
        camp.wood += wood
        camp.meat += meat
        camp.total_wood_delivered += wood
        camp.total_meat_delivered += meat
    return (wood, meat)


class MercenaryCompanion:
    """Autonomous tactical companion hired inside Camp; loots drops, recovers at Camp when downed, obeys unlocked rings."""

    def __init__(self, hero_class: str, index: int, x: float, y: float) -> None:
        self.hero_class = hero_class
        self.index = index
        self.cfg = HERO_CLASSES[hero_class]
        self.radius: float = 17.0
        self.x: float = x + math.cos(index * 1.6) * 58.0
        self.y: float = y + math.sin(index * 1.6) * 58.0
        self.max_hp: float = self.cfg.max_hp
        self.hp: float = self.max_hp
        self.invuln_timer: float = 0.0
        self.hit_flash_timer: float = 0.0
        self.is_recovering: bool = False
        self.attack_timer: float = 0.0
        self.skill_timer: float = 2.0 + index * 1.5
        self.backpack: List[str] = []
        self.capacity: int = MERCENARY_CARGO_CAPACITY
        self.status_mode: str = "COMBAT"

    @property
    def is_backpack_full(self) -> bool:
        return len(self.backpack) >= self.capacity

    def take_damage(self, amount: float) -> float:
        if self.is_recovering or self.invuln_timer > 0.0 or self.hp <= 0.0:
            return 0.0
        actual = max(1.0, float(round(amount)))
        self.hp = max(0.0, self.hp - actual)
        self.invuln_timer = 0.45
        self.hit_flash_timer = 0.14
        if self.hp <= 0.0:
            self.is_recovering = True
            self.status_mode = "RECOVERING"
        return actual

    def update(
        self,
        dt: float,
        player,
        camp,
        animals: list,
        projectiles: List[Projectile],
        drops: Optional[list] = None,
        max_unlocked_radius: Optional[float] = None,
        on_enemy_defeated=None,
    ) -> Optional[str]:
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.skill_timer = max(0.0, self.skill_timer - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)
        drop_list = drops if drops is not None else []

        # Sync max_hp with Player's armor upgrades
        desired_max_hp = self.cfg.max_hp + get_armor_bonus_hp(player.armor_level)
        if desired_max_hp > self.max_hp:
            diff = desired_max_hp - self.max_hp
            self.max_hp = desired_max_hp
            if not self.is_recovering:
                self.hp = min(self.max_hp, self.hp + diff)

        from .settings import get_unlocked_max_radius
        max_r = max_unlocked_radius if max_unlocked_radius is not None else get_unlocked_max_radius(camp.level)

        # 0. Downed -> retreat to Camp Hearth, deposit cargo, and heal 20%/s until full
        if self.is_recovering:
            self.status_mode = "RECOVERING"
            dx = camp.x - self.x
            dy = camp.y - self.y
            d = math.hypot(dx, dy)
            hearth_r = max(56.0, camp.courtyard_radius * 0.36)
            if d > hearth_r and d > 0.0:
                speed = 215.0 * self.cfg.speed_mult
                self.x += (dx / d) * min(d, speed * dt)
                self.y += (dy / d) * min(d, speed * dt)
            else:
                _deposit_cargo_to_camp(self.backpack, camp)
                self.hp = min(self.max_hp, self.hp + self.max_hp * COMPANION_HEAL_PCT_PER_SEC * dt)
                if self.hp >= self.max_hp:
                    self.hp = self.max_hp
                    self.is_recovering = False
                    self.status_mode = "COMBAT"
            self.x, self.y = clamp_circular_position(self.x, self.y, 16.0, camp.level)
            return None

        # 1. Full backpack -> deposit directly to Camp Hearth
        if self.is_backpack_full:
            self.status_mode = "DEPOSITING"
            dx = camp.x - self.x
            dy = camp.y - self.y
            d = math.hypot(dx, dy)
            arrival = max(66.0, camp.courtyard_radius * 0.42)
            if d > arrival and d > 0.0:
                speed = 240.0 * self.cfg.speed_mult
                self.x += (dx / d) * min(d, speed * dt)
                self.y += (dy / d) * min(d, speed * dt)
                self.x, self.y = clamp_circular_position(self.x, self.y, 16.0, camp.level)
            else:
                w, m = _deposit_cargo_to_camp(self.backpack, camp)
                if w > 0 or m > 0:
                    return f"打手{self.cfg.zh_name} 存入營地 (木{w} 肉{m})"
            return None

        # 2. Pick nearest hostile enemy STRICTLY inside unlocked rings
        target = None
        best_dist = 440.0
        for a in animals:
            if not a.alive or a.species == "deer":
                continue
            if math.hypot(a.x - CAMP_CENTER_X, a.y - CAMP_CENTER_Y) > max_r:
                continue
            d_p = math.hypot(a.x - player.x, a.y - player.y)
            d_c = math.hypot(a.x - camp.x, a.y - camp.y)
            score_d = min(d_p, d_c * 0.95)
            if score_d < best_dist:
                best_dist = score_d
                target = a

        if target is not None:
            self.status_mode = "COMBAT"
            dx = target.x - self.x
            dy = target.y - self.y
            d = math.hypot(dx, dy)
            ideal_dist = self.cfg.attack_range * 0.78 if self.cfg.is_ranged else 44.0
            if d > ideal_dist and d > 0.0:
                desired_x = target.x - (dx / d) * ideal_dist
                desired_y = target.y - (dy / d) * ideal_dist
                mdx = desired_x - self.x
                mdy = desired_y - self.y
                md = math.hypot(mdx, mdy)
                if md > 6.0:
                    speed = 235.0 * self.cfg.speed_mult
                    self.x += (mdx / md) * min(md, speed * dt)
                    self.y += (mdy / md) * min(md, speed * dt)

            if d <= self.cfg.attack_range and self.attack_timer <= 0.0:
                self.attack_timer = self.cfg.attack_cooldown * 1.25
                weapon_base = UPGRADE_TABLES["weapon"][min(player.weapon_level, len(UPGRADE_TABLES["weapon"])) - 1][3]
                dmg = float(round(weapon_base * self.cfg.damage_mult * 0.72))
                ang = math.atan2(target.y - self.y, target.x - self.x)
                if self.cfg.is_ranged:
                    kind = "merc_mage" if self.hero_class == "mage" else "merc_arrow"
                    projectiles.append(
                        Projectile(
                            self.x,
                            self.y,
                            ang,
                            460.0 if self.hero_class == "archer" else 390.0,
                            dmg,
                            kind,
                            0.8,
                            self.cfg.aoe_radius * 0.75,
                            False,
                            max_allowed_radius=max_r,
                        )
                    )
                else:
                    if self.cfg.aoe_radius > 0.0:
                        cleave_r = self.cfg.aoe_radius * 0.85
                        for sub in animals:
                            if not sub.alive or sub.species == "deer":
                                continue
                            if math.hypot(sub.x - CAMP_CENTER_X, sub.y - CAMP_CENTER_Y) > max_r:
                                continue
                            if sub is target or math.hypot(sub.x - target.x, sub.y - target.y) <= cleave_r + sub.radius:
                                if sub.take_damage(dmg, self.x, self.y, from_player=True):
                                    if on_enemy_defeated is not None:
                                        on_enemy_defeated(sub)
                    else:
                        if target.take_damage(dmg, self.x, self.y, from_player=True):
                            if on_enemy_defeated is not None:
                                on_enemy_defeated(target)
        else:
            # 3. Post-combat auto-looting nearby drops STRICTLY inside unlocked rings
            nearest_drop = None
            best_drop_d = 420.0
            for drop in drop_list:
                if drop.collected or getattr(drop, "expired", False):
                    continue
                if math.hypot(drop.x - CAMP_CENTER_X, drop.y - CAMP_CENTER_Y) > max_r - 10.0:
                    continue
                dd = math.hypot(drop.x - self.x, drop.y - self.y)
                if dd < best_drop_d:
                    best_drop_d = dd
                    nearest_drop = drop

            if nearest_drop is not None:
                self.status_mode = "LOOTING"
                dx = nearest_drop.x - self.x
                dy = nearest_drop.y - self.y
                dd = math.hypot(dx, dy)
                if dd > 20.0 and dd > 0.0:
                    speed = 230.0 * self.cfg.speed_mult
                    self.x += (dx / dd) * min(dd, speed * dt)
                    self.y += (dy / dd) * min(dd, speed * dt)
                if math.hypot(nearest_drop.x - self.x, nearest_drop.y - self.y) <= 28.0:
                    nearest_drop.collected = True
                    self.backpack.append(nearest_drop.resource_type)
            else:
                self.status_mode = "COMBAT"
                orbit_ang = self.index * (math.pi * 0.5) + 0.6
                anchor_x = player.x + math.cos(orbit_ang) * 54.0
                anchor_y = player.y + math.sin(orbit_ang) * 54.0
                mdx = anchor_x - self.x
                mdy = anchor_y - self.y
                md = math.hypot(mdx, mdy)
                if md > 6.0:
                    speed = 235.0 * self.cfg.speed_mult
                    self.x += (mdx / md) * min(md, speed * dt)
                    self.y += (mdy / md) * min(md, speed * dt)

        # Opportunistic pickup along path inside unlocked rings
        if not self.is_backpack_full:
            for drop in drop_list:
                if drop.collected or getattr(drop, "expired", False):
                    continue
                if math.hypot(drop.x - CAMP_CENTER_X, drop.y - CAMP_CENTER_Y) > max_r - 10.0:
                    continue
                if math.hypot(drop.x - self.x, drop.y - self.y) <= 26.0:
                    drop.collected = True
                    self.backpack.append(drop.resource_type)
                    if self.is_backpack_full:
                        break

        self.x, self.y = clamp_circular_position(self.x, self.y, 16.0, camp.level)

        # Periodic helper skill (respecting max_r)
        if target is not None and self.skill_timer <= 0.0:
            self.skill_timer = self.cfg.skill_cooldown * 1.25
            if self.hero_class == "mage":
                for a in animals:
                    if (
                        a.alive
                        and a.species != "deer"
                        and math.hypot(a.x - CAMP_CENTER_X, a.y - CAMP_CENTER_Y) <= max_r
                        and math.hypot(a.x - self.x, a.y - self.y) <= 210.0
                    ):
                        a.confused_timer = max(a.confused_timer, 1.5)
                return f"傭兵{self.cfg.zh_name} 施放混亂迷霧"
            if self.hero_class == "warrior":
                for a in animals:
                    if (
                        a.alive
                        and a.species != "deer"
                        and math.hypot(a.x - CAMP_CENTER_X, a.y - CAMP_CENTER_Y) <= max_r
                        and math.hypot(a.x - self.x, a.y - self.y) <= 170.0
                    ):
                        a.stunned_timer = max(a.stunned_timer, 1.5)
                return f"傭兵{self.cfg.zh_name} 戰吼暈眩"
            if self.hero_class == "tank":
                for a in animals:
                    if (
                        a.alive
                        and a.species != "deer"
                        and math.hypot(a.x - CAMP_CENTER_X, a.y - CAMP_CENTER_Y) <= max_r
                        and math.hypot(a.x - self.x, a.y - self.y) <= 260.0
                    ):
                        a.taunt_timer = 3.5
                        a.taunt_x = self.x
                        a.taunt_y = self.y
                return f"傭兵{self.cfg.zh_name} 吸取仇恨"
        return None

    def draw(self, surface: pygame.Surface, small_font: pygame.font.Font, cam_x: float, cam_y: float) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        pygame.draw.ellipse(surface, (12, 24, 16), (sx - 15, sy + 9, 30, 10))
        col = (255, 255, 255) if self.hit_flash_timer > 0.0 else ((100, 116, 139) if self.is_recovering else self.cfg.color)
        hi_col = (min(255, col[0] + 35), min(255, col[1] + 35), min(255, col[2] + 35))
        border = (245, 158, 11) if self.is_recovering else ((52, 211, 153) if self.status_mode == "DEPOSITING" else (15, 23, 42))
        pygame.draw.circle(surface, col, (sx, sy), int(self.radius))
        pygame.draw.circle(surface, hi_col, (sx - 3, sy - 3), max(4, int(self.radius) - 6))
        pygame.draw.circle(surface, border, (sx, sy), int(self.radius), 2)
        # Face & eyes
        pygame.draw.circle(surface, (248, 218, 190), (sx, sy - 4), 7)
        pygame.draw.circle(surface, (15, 23, 42), (sx - 2, sy - 4), 1)
        pygame.draw.circle(surface, (15, 23, 42), (sx + 2, sy - 4), 1)
        # Mini class headgear matching Player
        if self.hero_class == "mage":
            pygame.draw.polygon(surface, (107, 33, 168), [(sx - 8, sy - 10), (sx + 1, sy - 22), (sx + 8, sy - 10)])
            pygame.draw.line(surface, (245, 194, 82), (sx - 7, sy - 10), (sx + 7, sy - 10), 2)
        elif self.hero_class == "archer":
            pygame.draw.polygon(surface, (21, 128, 61), [(sx - 9, sy - 7), (sx, sy - 17), (sx + 9, sy - 7)])
        elif self.hero_class == "warrior":
            pygame.draw.polygon(surface, (248, 250, 252), [(sx - 7, sy - 9), (sx - 12, sy - 16), (sx - 4, sy - 12)])
            pygame.draw.polygon(surface, (248, 250, 252), [(sx + 7, sy - 9), (sx + 12, sy - 16), (sx + 4, sy - 12)])
        elif self.hero_class == "assassin":
            pygame.draw.rect(surface, (159, 18, 57), (sx - 8, sy - 11, 16, 4), border_radius=2)
        else:
            pygame.draw.rect(surface, (71, 85, 105), (sx - 8, sy - 13, 16, 7), border_radius=3)
        suffix = " (休養中)" if self.is_recovering else (f" [{len(self.backpack)}/{self.capacity}]" if self.backpack else "")
        tag = small_font.render(f"打手·{self.cfg.zh_name}{suffix}", True, (253, 230, 138) if self.is_recovering else (248, 250, 252))
        surface.blit(tag, (sx - tag.get_width() // 2, sy - 35))
        if self.hp < self.max_hp or self.is_recovering:
            bw = 34
            ratio = max(0.0, self.hp / max(1.0, self.max_hp))
            pygame.draw.rect(surface, (15, 23, 19), (sx - bw // 2, sy + 20, bw, 4))
            pygame.draw.rect(surface, (245, 158, 11) if self.is_recovering else (34, 197, 94), (sx - bw // 2, sy + 20, int(bw * ratio), 4))


class LumberjackWorker:
    """Camp-hired woodcutter: chops trees & gathers drops inside unlocked rings, retreats & recovers at Camp."""

    def __init__(self, index: int, camp_x: float, camp_y: float) -> None:
        self.index = index
        ang = (index / 4.0) * math.tau + 0.5
        self.radius: float = 15.0
        self.x: float = camp_x + math.cos(ang) * 85.0
        self.y: float = camp_y + math.sin(ang) * 85.0
        self.max_hp: float = 90.0
        self.hp: float = 90.0
        self.invuln_timer: float = 0.0
        self.hit_flash_timer: float = 0.0
        self.is_recovering: bool = False
        self.backpack: List[str] = []
        self.capacity: int = LUMBERJACK_CARGO_CAPACITY
        self.chop_timer: float = 0.0
        self.swing_timer: float = 0.0
        self.facing_angle: float = 0.0
        self.state: str = "CHOPPING"

    @property
    def is_backpack_full(self) -> bool:
        return len(self.backpack) >= self.capacity

    def take_damage(self, amount: float) -> float:
        if self.is_recovering or self.invuln_timer > 0.0 or self.hp <= 0.0:
            return 0.0
        actual = max(1.0, float(round(amount)))
        self.hp = max(0.0, self.hp - actual)
        self.invuln_timer = 0.45
        self.hit_flash_timer = 0.14
        if self.hp <= 0.0:
            self.is_recovering = True
            self.state = "RECOVERING"
        return actual

    def update(
        self,
        dt: float,
        is_night: bool,
        camp,
        max_unlocked_radius: float,
        trees: list,
        drops: list,
        on_tree_defeated=None,
    ) -> Optional[str]:
        self.chop_timer = max(0.0, self.chop_timer - dt)
        self.swing_timer = max(0.0, self.swing_timer - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.hit_flash_timer = max(0.0, self.hit_flash_timer - dt)

        desired_max_hp = 90.0 + (camp.level - 1) * 15.0
        if desired_max_hp > self.max_hp:
            diff = desired_max_hp - self.max_hp
            self.max_hp = desired_max_hp
            if not self.is_recovering:
                self.hp = min(self.max_hp, self.hp + diff)

        speed = 185.0
        chop_dmg = 22.0

        # 0. Downed -> retreat to Camp Hearth & heal 20%/s
        if self.is_recovering:
            self.state = "RECOVERING"
            dx = camp.x - self.x
            dy = camp.y - self.y
            d = math.hypot(dx, dy)
            hearth_r = max(56.0, camp.courtyard_radius * 0.36)
            if d > hearth_r and d > 0.0:
                self.facing_angle = math.atan2(dy, dx)
                self.x += (dx / d) * min(d, speed * 1.15 * dt)
                self.y += (dy / d) * min(d, speed * 1.15 * dt)
            else:
                _deposit_cargo_to_camp(self.backpack, camp)
                self.hp = min(self.max_hp, self.hp + self.max_hp * COMPANION_HEAL_PCT_PER_SEC * dt)
                if self.hp >= self.max_hp:
                    self.hp = self.max_hp
                    self.is_recovering = False
                    self.state = "SHELTERED" if is_night else "CHOPPING"
            self.x, self.y = clamp_circular_position(self.x, self.y, 15.0, camp.level)
            return None

        # 1. Night Shelter: retreat to Camp Hearth & deposit cargo
        if is_night:
            dx = camp.x - self.x
            dy = camp.y - self.y
            d = math.hypot(dx, dy)
            safe_r = max(56.0, camp.courtyard_radius * 0.42)
            if d > safe_r and d > 0.0:
                self.state = "DEPOSITING" if self.backpack else "SHELTERED"
                self.facing_angle = math.atan2(dy, dx)
                self.x += (dx / d) * min(d, speed * 1.15 * dt)
                self.y += (dy / d) * min(d, speed * 1.15 * dt)
            else:
                self.state = "SHELTERED"
                if self.backpack:
                    _deposit_cargo_to_camp(self.backpack, camp)
                if self.hp < self.max_hp:
                    self.hp = min(self.max_hp, self.hp + self.max_hp * COMPANION_HEAL_PCT_PER_SEC * 0.5 * dt)
            self.x, self.y = clamp_circular_position(self.x, self.y, 15.0, camp.level)
            return None

        # 2. Full backpack -> deposit directly to Camp Hearth
        if self.is_backpack_full:
            self.state = "DEPOSITING"
            dx = camp.x - self.x
            dy = camp.y - self.y
            d = math.hypot(dx, dy)
            arrival = max(66.0, camp.courtyard_radius * 0.42)
            if d > arrival and d > 0.0:
                self.facing_angle = math.atan2(dy, dx)
                self.x += (dx / d) * min(d, speed * dt)
                self.y += (dy / d) * min(d, speed * dt)
            else:
                w, m = _deposit_cargo_to_camp(self.backpack, camp)
                if w > 0 or m > 0:
                    return f"伐木工 存入營地 (木{w} 肉{m})"
            self.x, self.y = clamp_circular_position(self.x, self.y, 15.0, camp.level)
            return None

        # 3. Gather nearby ground drops STRICTLY inside unlocked rings
        nearest_drop = None
        best_drop_d = 340.0
        for drop in drops:
            if drop.collected or getattr(drop, "expired", False):
                continue
            if math.hypot(drop.x - camp.x, drop.y - camp.y) > max_unlocked_radius - 10.0:
                continue
            dd = math.hypot(drop.x - self.x, drop.y - self.y)
            if dd < best_drop_d:
                best_drop_d = dd
                nearest_drop = drop

        if nearest_drop is not None:
            self.state = "LOOTING"
            dx = nearest_drop.x - self.x
            dy = nearest_drop.y - self.y
            dd = math.hypot(dx, dy)
            if dd > 20.0 and dd > 0.0:
                self.facing_angle = math.atan2(dy, dx)
                self.x += (dx / dd) * min(dd, speed * dt)
                self.y += (dy / dd) * min(dd, speed * dt)
            if math.hypot(nearest_drop.x - self.x, nearest_drop.y - self.y) <= 28.0:
                nearest_drop.collected = True
                self.backpack.append(nearest_drop.resource_type)
        else:
            # 4. Chop nearest alive tree STRICTLY inside unlocked rings
            best_tree = None
            best_tree_d = 999999.0
            for tree in trees:
                if not tree.alive:
                    continue
                if math.hypot(tree.x - camp.x, tree.y - camp.y) > max_unlocked_radius - 20.0:
                    continue
                td = math.hypot(tree.x - self.x, tree.y - self.y)
                if td < best_tree_d:
                    best_tree_d = td
                    best_tree = tree

            if best_tree is not None:
                self.state = "CHOPPING"
                dx = best_tree.x - self.x
                dy = best_tree.y - self.y
                td = math.hypot(dx, dy)
                if td > 0.0:
                    self.facing_angle = math.atan2(dy, dx)
                reach = best_tree.radius + 22.0
                if td > reach and td > 0.0:
                    self.x += (dx / td) * min(td, speed * dt)
                    self.y += (dy / td) * min(td, speed * dt)
                elif self.chop_timer <= 0.0:
                    self.chop_timer = 0.55
                    self.swing_timer = 0.16
                    if best_tree.take_damage(chop_dmg, self.x, self.y, from_player=False):
                        if on_tree_defeated is not None:
                            on_tree_defeated(best_tree)

        if not self.is_backpack_full:
            for drop in drops:
                if drop.collected or getattr(drop, "expired", False):
                    continue
                if math.hypot(drop.x - camp.x, drop.y - camp.y) > max_unlocked_radius - 10.0:
                    continue
                if math.hypot(drop.x - self.x, drop.y - self.y) <= 26.0:
                    drop.collected = True
                    self.backpack.append(drop.resource_type)
                    if self.is_backpack_full:
                        break

        self.x, self.y = clamp_circular_position(self.x, self.y, 15.0, camp.level)
        return None

    def draw(self, surface: pygame.Surface, small_font: pygame.font.Font, cam_x: float, cam_y: float) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        pygame.draw.ellipse(surface, (12, 24, 16), (sx - 14, sy + 9, 28, 9))
        if not self.is_recovering:
            axe_ang = self.facing_angle + (math.sin(self.swing_timer * 30.0) * 0.9 if self.swing_timer > 0.0 else 0.0)
            ax_end = (int(sx + math.cos(axe_ang) * 21), int(sy + math.sin(axe_ang) * 21))
            pygame.draw.line(surface, (146, 92, 46), (sx, sy), ax_end, 3)
            # Gleaming steel axe blade
            px_a, py_a = -math.sin(axe_ang) * 6.0, math.cos(axe_ang) * 6.0
            blade_pts = [
                (int(ax_end[0] + px_a), int(ax_end[1] + py_a)),
                (int(ax_end[0] + math.cos(axe_ang) * 4), int(ax_end[1] + math.sin(axe_ang) * 4)),
                (int(ax_end[0] - px_a), int(ax_end[1] - py_a)),
            ]
            pygame.draw.polygon(surface, (226, 232, 240), blade_pts)
            pygame.draw.polygon(surface, (71, 85, 105), blade_pts, 1)
        col = (255, 255, 255) if self.hit_flash_timer > 0.0 else (
            (100, 116, 139) if (self.state == "SHELTERED" or self.is_recovering) else (217, 119, 6)
        )
        border = (245, 158, 11) if self.is_recovering else ((52, 211, 153) if self.state == "DEPOSITING" else (254, 243, 199))
        pygame.draw.circle(surface, col, (sx, sy), int(self.radius))
        pygame.draw.circle(surface, border, (sx, sy), int(self.radius), 2)
        pygame.draw.circle(surface, (248, 218, 190), (sx, sy - 4), 7)
        pygame.draw.circle(surface, (24, 24, 28), (sx - 2, sy - 4), 1)
        pygame.draw.circle(surface, (24, 24, 28), (sx + 2, sy - 4), 1)
        # Lumberjack straw sun-hat
        pygame.draw.ellipse(surface, (234, 179, 8), (sx - 12, sy - 13, 24, 7))
        pygame.draw.ellipse(surface, (146, 64, 14), (sx - 12, sy - 13, 24, 7), 1)
        pygame.draw.rect(surface, (250, 204, 21), (sx - 6, sy - 16, 12, 5), border_radius=2)
        suffix = (
            " (休養中)"
            if self.is_recovering
            else (" (夜間避險)" if self.state == "SHELTERED" else (f" [{len(self.backpack)}/{self.capacity}]" if self.backpack else ""))
        )
        tag = small_font.render(f"伐木工{suffix}", True, (253, 230, 138))
        surface.blit(tag, (sx - tag.get_width() // 2, sy - 30))
        if self.hp < self.max_hp or self.is_recovering:
            bw = 30
            ratio = max(0.0, self.hp / max(1.0, self.max_hp))
            pygame.draw.rect(surface, (15, 23, 19), (sx - bw // 2, sy + 18, bw, 4))
            pygame.draw.rect(surface, (245, 158, 11) if self.is_recovering else (34, 197, 94), (sx - bw // 2, sy + 18, int(bw * ratio), 4))
