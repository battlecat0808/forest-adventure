"""Harvestable trees, aggressive wild beasts, 5-Tier Bosses (+6s out-of-combat regen), and dropped items."""

import math
import random
from typing import Dict, List, Optional, Tuple

import pygame

from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    CHEST_RARITIES,
    C_GOLD,
    C_GREEN_HP,
    C_MEAT_RED,
    C_RED_HP,
    C_WOOD_BROWN,
    DROPPED_ITEM_LIFETIME,
    RING_BANDS,
    WORLD_RADIUS,
)


class DroppedItem:
    """Magnetically snaps to player when backpack has room; despawns silently after 30s."""

    def __init__(self, x: float, y: float, resource_type: str) -> None:
        self.x: float = x
        self.y: float = y
        angle = random.uniform(0.0, math.tau)
        speed = random.uniform(75.0, 140.0)
        self.vx: float = math.cos(angle) * speed
        self.vy: float = math.sin(angle) * speed
        self.resource_type: str = resource_type
        self.age: float = 0.0
        self.collected: bool = False
        self.expired: bool = False

    def update(self, dt: float, player_x: float, player_y: float, can_collect: bool) -> None:
        self.age += dt
        if self.age >= DROPPED_ITEM_LIFETIME:
            self.expired = True
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= max(0.0, 1.0 - 6.5 * dt)
        self.vy *= max(0.0, 1.0 - 6.5 * dt)

        if can_collect and self.age > 0.14:
            dx = player_x - self.x
            dy = player_y - self.y
            dist = math.hypot(dx, dy)
            if dist < 115.0 and dist > 0.0:
                pull = 390.0 * (1.2 - dist / 140.0)
                self.x += (dx / dist) * pull * dt
                self.y += (dy / dist) * pull * dt
                if math.hypot(player_x - self.x, player_y - self.y) < 22.0:
                    self.collected = True

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y + math.sin(self.age * 4.5) * 3.0)
        pygame.draw.ellipse(surface, (13, 25, 17), (sx - 10, sy + 5, 20, 7))
        if self.resource_type == "wood":
            pygame.draw.rect(surface, C_WOOD_BROWN, (sx - 10, sy - 5, 20, 10), border_radius=3)
            pygame.draw.rect(surface, (111, 68, 31), (sx - 10, sy - 5, 20, 10), 2, border_radius=3)
        else:
            pygame.draw.circle(surface, C_MEAT_RED, (sx, sy), 8)
            pygame.draw.circle(surface, (127, 29, 29), (sx, sy), 8, 2)
            pygame.draw.circle(surface, (245, 232, 214), (sx + 4, sy - 2), 3)


class ResourceNode:
    """Base OOP entity for harvestable resources & huntable creatures."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float,
        max_hp: float,
        resource_type: str,
        drop_count: int,
        respawn_delay: float,
    ) -> None:
        self.home_x = x
        self.home_y = y
        self.x = x
        self.y = y
        self.radius = radius
        self.max_hp = max_hp
        self.hp = max_hp
        self.resource_type = resource_type
        self.drop_count = drop_count
        self.respawn_delay = respawn_delay
        self.alive: bool = True
        self.respawn_timer: float = 0.0
        self.flash_timer: float = 0.0
        self.shake_timer: float = 0.0
        self.hit_bar_timer: float = 0.0

    def take_damage(self, amount: float, attacker_x: float = 0.0, attacker_y: float = 0.0, from_player: bool = True) -> bool:
        if not self.alive:
            return False
        self.hp = max(0.0, self.hp - amount)
        self.flash_timer = 0.14
        self.shake_timer = 0.16
        self.hit_bar_timer = 2.6
        if self.hp <= 0.0:
            self.alive = False
            self.respawn_timer = self.respawn_delay
            return True
        return False

    def tick_respawn(self, dt: float) -> bool:
        self.flash_timer = max(0.0, self.flash_timer - dt)
        self.shake_timer = max(0.0, self.shake_timer - dt)
        self.hit_bar_timer = max(0.0, self.hit_bar_timer - dt)
        if not self.alive and self.respawn_delay < 9000.0:
            self.respawn_timer -= dt
            if self.respawn_timer <= 0.0:
                self.alive = True
                self.hp = self.max_hp
                self.x = self.home_x
                self.y = self.home_y
                return True
        return False


class TreeNode(ResourceNode):
    """Harvestable pine/oak/elderwood/golden trees yielding 3-5 wood (Golden 2x)."""

    def __init__(self, x: float, y: float, tier: int = 1, is_golden: bool = False) -> None:
        tier_hp = {1: 36.0, 2: 68.0, 3: 106.0, 4: 155.0}
        base_hp = tier_hp.get(tier, 106.0)
        tier_drops = {1: 3, 2: 4, 3: 4, 4: 5}
        base_drops = tier_drops.get(tier, 4)
        super().__init__(
            x=x,
            y=y,
            radius=20.0 + tier * 2.5,
            max_hp=float(round(base_hp * 1.4)) if is_golden else base_hp,
            resource_type="wood",
            drop_count=base_drops * 2 if is_golden else base_drops,
            respawn_delay=18.0 if is_golden else 12.0,
        )
        self.tier = tier
        self.is_golden = is_golden
        self.sway_seed = random.uniform(0.0, math.tau)

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float, elapsed: float = 0.0) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        if not self.alive:
            pygame.draw.circle(surface, (111, 68, 31), (sx, sy), 11)
            pygame.draw.circle(surface, (196, 140, 82), (sx, sy), 7)
            return

        jx = int(math.sin(elapsed * 45.0) * 3.0) if self.shake_timer > 0.0 else 0
        sway = int(math.sin(elapsed * 1.8 + self.sway_seed) * 1.6)
        r = int(self.radius)

        if self.is_golden:
            aura_r = int(self.radius + 7 + math.sin(elapsed * 4.0) * 2.5)
            pygame.draw.circle(surface, (250, 204, 21), (sx + jx + sway, sy - 10), aura_r, 2)

        pygame.draw.ellipse(surface, (16, 32, 21), (sx - int(r * 0.85), sy + 6, int(r * 1.7), 12))
        pygame.draw.rect(surface, (111, 68, 31), (sx + jx - 6, sy - 4, 12, 18), border_radius=3)

        if self.flash_timer > 0.0:
            outer_col = (226, 245, 220)
            inner_col = (255, 255, 255)
        elif self.is_golden:
            outer_col = (234, 179, 8)
            inner_col = (254, 240, 138)
        elif self.tier == 1:
            outer_col = (46, 125, 72)
            inner_col = (72, 162, 96)
        elif self.tier == 2:
            outer_col = (32, 98, 66)
            inner_col = (52, 134, 88)
        elif self.tier == 3:
            outer_col = (27, 76, 58)
            inner_col = (48, 112, 82)
        else:
            outer_col = (24, 59, 54)
            inner_col = (39, 89, 78)

        cx = sx + jx + sway
        cy = sy - 10
        pygame.draw.circle(surface, outer_col, (cx, cy), r)
        pygame.draw.circle(surface, (14, 30, 20), (cx, cy), r, 2)
        pygame.draw.circle(surface, inner_col, (cx - 4, cy - 4), max(6, int(r * 0.64)))

        if self.hit_bar_timer > 0.0 and self.hp < self.max_hp:
            w = 40
            ratio = max(0.0, self.hp / self.max_hp)
            pygame.draw.rect(surface, (14, 22, 17), (sx - w // 2, sy - r - 18, w, 6), border_radius=2)
            pygame.draw.rect(surface, C_GREEN_HP if ratio > 0.35 else C_RED_HP, (sx - w // 2, sy - r - 18, int(w * ratio), 5))


SPECIES_STATS: Dict[str, Dict[str, float]] = {
    "deer": {"radius": 18, "hp": 42, "drops": 2, "respawn": 13, "speed": 150, "damage": 0, "sight": 240},
    "boar": {"radius": 22, "hp": 115, "drops": 3, "respawn": 15, "speed": 132, "damage": 34, "sight": 390},
    "wolf": {"radius": 19, "hp": 135, "drops": 4, "respawn": 17, "speed": 175, "damage": 40, "sight": 500},
    "bear": {"radius": 28, "hp": 290, "drops": 6, "respawn": 22, "speed": 122, "damage": 56, "sight": 460},
    "alpha_boss": {"radius": 38, "hp": 960, "drops": 14, "respawn": 32, "speed": 132, "damage": 72, "sight": 600},
    "beta_boss": {"radius": 42, "hp": 1800, "drops": 20, "respawn": 32, "speed": 140, "damage": 92, "sight": 660},
    "gamma_boss": {"radius": 46, "hp": 3100, "drops": 32, "respawn": 32, "speed": 148, "damage": 108, "sight": 730},
    "delta_boss": {"radius": 44, "hp": 4200, "drops": 38, "respawn": 36, "speed": 156, "damage": 124, "sight": 780},
    "omega_boss": {"radius": 52, "hp": 6200, "drops": 52, "respawn": 40, "speed": 118, "damage": 145, "sight": 820},
}


class AnimalEntity(ResourceNode):
    """Wild beast, night raider, or 5-Tier Boss with out-of-combat regen and nearest-unit aggro."""

    def __init__(
        self,
        x: float,
        y: float,
        species: str,
        min_ring_r: float = 360.0,
        max_ring_r: float = float(WORLD_RADIUS - 30),
        is_raider: bool = False,
        hp_mult: float = 1.0,
        speed_mult: float = 1.0,
        damage_mult: Optional[float] = None,
    ) -> None:
        cfg = SPECIES_STATS[species]
        super().__init__(
            x=x,
            y=y,
            radius=cfg["radius"],
            max_hp=round(cfg["hp"] * hp_mult),
            resource_type="meat",
            drop_count=int(cfg["drops"]),
            respawn_delay=99999.0 if is_raider else cfg["respawn"],
        )
        self.species: str = species
        self.is_raider: bool = is_raider
        self.min_ring_r: float = min_ring_r
        self.max_ring_r: float = max_ring_r
        self.move_speed: float = cfg["speed"] * speed_mult
        eff_dmg_mult = damage_mult if damage_mult is not None else (1.0 + (hp_mult - 1.0) * 0.5)
        self.contact_damage: float = float(round(cfg["damage"] * eff_dmg_mult))
        self.sight_radius: float = float(WORLD_RADIUS) if is_raider else cfg["sight"]

        self.vx: float = 0.0
        self.vy: float = 0.0
        self.attack_cd_timer: float = 0.0
        self.patrol_angle: float = random.uniform(0.0, math.tau)
        self.patrol_timer: float = random.uniform(1.0, 2.5)

        # Boss Multi-Mode & 6s Out-of-Combat Regen
        self.time_since_player_hit: float = 99.0
        self.regen_tick_accum: float = 0.0
        mode_timers = {
            "alpha_boss": 1.25,
            "beta_boss": 1.05,
            "gamma_boss": 0.88,
            "delta_boss": 0.92,
            "omega_boss": 0.95,
        }
        self.mode_timer: float = mode_timers.get(species, 0.88)
        self.charge_windup: float = 0.0
        self.charge_active: float = 0.0
        self.slam_windup_timer: float = 0.0
        self.slam_radius: float = 235.0 if species == "omega_boss" else (195.0 if species == "gamma_boss" else 165.0)
        self.barrage_windup: float = 0.0
        self.frost_fan_windup: float = 0.0
        self.frost_fan_angle: float = 0.0
        self.frost_nova_windup: float = 0.0
        self.frost_nova_radius: float = 165.0
        self.root_windup: float = 0.0
        self.root_target_x: float = x
        self.root_target_y: float = y
        self.summon_70_done: bool = False
        self.summon_35_done: bool = False

        # Crowd Control & Taunt
        self.confused_timer: float = 0.0
        self.stunned_timer: float = 0.0
        self.taunt_timer: float = 0.0
        self.taunt_x: float = float(CAMP_CENTER_X)
        self.taunt_y: float = float(CAMP_CENTER_Y)
        self.pending_thorns: List[float] = []
        self.pending_frost_bolts: List[float] = []
        self.pending_frost_nova: bool = False
        self.pending_frost_nova_pos: Optional[Tuple[float, float]] = None
        self.pending_root_snare: Optional[Tuple[float, float]] = None
        self.pending_summons: int = 0
        self.killed_by_confusion: List["AnimalEntity"] = []

    @property
    def is_boss(self) -> bool:
        return self.species in ("alpha_boss", "beta_boss", "gamma_boss", "delta_boss", "omega_boss")

    @property
    def boss_tier(self) -> int:
        tiers = {"alpha_boss": 1, "beta_boss": 2, "gamma_boss": 3, "delta_boss": 4, "omega_boss": 5}
        return tiers.get(self.species, 0)

    def take_damage(self, amount: float, attacker_x: float = 0.0, attacker_y: float = 0.0, from_player: bool = True) -> bool:
        if not self.alive:
            return False
        if from_player:
            self.time_since_player_hit = 0.0
        killed = super().take_damage(amount, attacker_x, attacker_y, from_player)
        if not killed and (attacker_x != 0.0 or attacker_y != 0.0):
            dx = self.x - attacker_x
            dy = self.y - attacker_y
            dist = math.hypot(dx, dy)
            if dist > 0.0:
                kb = 5.0 if self.is_boss else 14.0
                self.x += (dx / dist) * kb
                self.y += (dy / dist) * kb
        return killed

    def _clamp_to_ring(
        self,
        max_unlocked_radius: Optional[float] = None,
        camp_courtyard_radius: float = 215.0,
    ) -> None:
        dx = self.x - CAMP_CENTER_X
        dy = self.y - CAMP_CENTER_Y
        dist = math.hypot(dx, dy)
        if dist == 0.0:
            return
        if self.is_raider:
            if dist > self.max_ring_r:
                self.x = CAMP_CENTER_X + (dx / dist) * self.max_ring_r
                self.y = CAMP_CENTER_Y + (dy / dist) * self.max_ring_r
            return

        # Once a creature's home ring is unlocked, it can roam freely across all unlocked rings
        # (no longer trapped inside its spawn ring), while still respecting Camp Sanctuary & outer boundary.
        home_dist = math.hypot(self.home_x - CAMP_CENTER_X, self.home_y - CAMP_CENTER_Y)
        if max_unlocked_radius is not None and home_dist <= max_unlocked_radius:
            eff_min_r = camp_courtyard_radius + 45.0
            eff_max_r = max(eff_min_r + 20.0, max_unlocked_radius - self.radius)
        else:
            eff_min_r = self.min_ring_r
            eff_max_r = self.max_ring_r

        if dist < eff_min_r:
            self.x = CAMP_CENTER_X + (dx / dist) * eff_min_r
            self.y = CAMP_CENTER_Y + (dy / dist) * eff_min_r
        elif dist > eff_max_r:
            self.x = CAMP_CENTER_X + (dx / dist) * eff_max_r
            self.y = CAMP_CENTER_Y + (dy / dist) * eff_max_r

    def _pick_nearest_unit_or_structure(
        self,
        player_x: float,
        player_y: float,
        player_invisible: bool,
        camp_x: float,
        camp_y: float,
        camp_courtyard_radius: float,
        walls: Optional[list],
        towers: Optional[list],
        companions: Optional[list],
    ) -> Tuple[str, float, float, float, Optional[object]]:
        """Return (mode, dist, tx, ty, target_obj) using strict nearest-unit distance priority."""
        if self.taunt_timer > 0.0:
            tx, ty = self.taunt_x, self.taunt_y
            td = math.hypot(tx - self.x, ty - self.y)
            taunt_comp = None
            best_c_dist = 55.0
            for c in (companions or ()):
                if getattr(c, "is_recovering", False) or getattr(c, "hp", 0.0) <= 0.0:
                    continue
                dc = math.hypot(c.x - tx, c.y - ty)
                if dc < best_c_dist:
                    best_c_dist = dc
                    taunt_comp = c
            if taunt_comp is not None and math.hypot(player_x - tx, player_y - ty) > 45.0:
                return ("companion", td, taunt_comp.x, taunt_comp.y, taunt_comp)
            return ("player", td, tx, ty, None)

        best_mode = "none"
        best_dist = 999999.0
        best_x = camp_x
        best_y = camp_y
        best_obj: Optional[object] = None

        if not player_invisible:
            p_from_camp = math.hypot(player_x - camp_x, player_y - camp_y)
            if self.is_raider or p_from_camp >= camp_courtyard_radius + 20.0:
                dp = math.hypot(player_x - self.x, player_y - self.y)
                if dp < best_dist:
                    best_mode = "player"
                    best_dist = dp
                    best_x = player_x
                    best_y = player_y
                    best_obj = None

        for c in (companions or ()):
            if getattr(c, "is_recovering", False) or getattr(c, "hp", 0.0) <= 0.0:
                continue
            c_from_camp = math.hypot(c.x - camp_x, c.y - camp_y)
            if not self.is_raider and c_from_camp < camp_courtyard_radius + 20.0:
                continue
            dc = math.hypot(c.x - self.x, c.y - self.y)
            if dc < best_dist:
                best_mode = "companion"
                best_dist = dc
                best_x = c.x
                best_y = c.y
                best_obj = c

        if self.is_raider:
            for w in (walls or ()):
                if not getattr(w, "alive", False):
                    continue
                dw = math.hypot(w.x - self.x, w.y - self.y)
                if dw < best_dist:
                    best_mode = "wall"
                    best_dist = dw
                    best_x = w.x
                    best_y = w.y
                    best_obj = w
            for t in (towers or ()):
                if not getattr(t, "alive", False):
                    continue
                dtow = math.hypot(t.x - self.x, t.y - self.y)
                if dtow < best_dist:
                    best_mode = "tower"
                    best_dist = dtow
                    best_x = t.x
                    best_y = t.y
                    best_obj = t
            dcamp = math.hypot(camp_x - self.x, camp_y - self.y)
            if dcamp < best_dist:
                best_mode = "furnace"
                best_dist = dcamp
                best_x = camp_x
                best_y = camp_y
                best_obj = "FURNACE"

        return (best_mode, best_dist, best_x, best_y, best_obj)

    def update_ai(
        self,
        dt: float,
        player_x: float,
        player_y: float,
        player_invisible: bool = False,
        all_animals: Optional[List["AnimalEntity"]] = None,
        camp_x: float = float(CAMP_CENTER_X),
        camp_y: float = float(CAMP_CENTER_Y),
        walls: Optional[list] = None,
        towers: Optional[list] = None,
        companions: Optional[list] = None,
        camp_courtyard_radius: float = 215.0,
        max_unlocked_radius: Optional[float] = None,
    ) -> Tuple[bool, float, Optional[object]]:
        """Update AI state; returns (slam_fired, hit_dmg, hit_target)."""
        self.attack_cd_timer = max(0.0, self.attack_cd_timer - dt)
        self.confused_timer = max(0.0, self.confused_timer - dt)
        self.stunned_timer = max(0.0, self.stunned_timer - dt)
        self.taunt_timer = max(0.0, self.taunt_timer - dt)
        self.time_since_player_hit += dt
        self.pending_thorns.clear()
        self.pending_frost_bolts.clear()
        self.pending_frost_nova = False
        self.pending_frost_nova_pos = None
        self.pending_root_snare = None
        self.pending_summons = 0
        self.killed_by_confusion.clear()

        if self.tick_respawn(dt):
            self.time_since_player_hit = 99.0
            self.summon_70_done = False
            self.summon_35_done = False
            self.vx = 0.0
            self.vy = 0.0
            self.attack_cd_timer = 0.0
            self.charge_windup = 0.0
            self.charge_active = 0.0
            self.slam_windup_timer = 0.0
            self.barrage_windup = 0.0
            self.frost_fan_windup = 0.0
            self.frost_nova_windup = 0.0
            self.root_windup = 0.0
            self.root_target_x = self.home_x
            self.root_target_y = self.home_y
            self.confused_timer = 0.0
            self.stunned_timer = 0.0
            self.taunt_timer = 0.0
            mode_timers = {
                "alpha_boss": 1.25,
                "beta_boss": 1.05,
                "gamma_boss": 0.88,
                "delta_boss": 0.92,
                "omega_boss": 0.95,
            }
            self.mode_timer = mode_timers.get(self.species, 0.88)
        if not self.alive:
            return (False, 0.0, None)

        # Boss out-of-combat regeneration after 6s without player damage
        if self.is_boss and self.time_since_player_hit >= 6.0 and self.hp < self.max_hp:
            self.hp = min(self.max_hp, self.hp + self.max_hp * 0.035 * dt)

        if self.stunned_timer > 0.0:
            return (False, 0.0, None)

        # Mage Confuse: attack nearest other animal
        if self.confused_timer > 0.0 and all_animals:
            nearest = None
            best_d = 260.0
            for other in all_animals:
                if other is self or not other.alive:
                    continue
                d = math.hypot(other.x - self.x, other.y - self.y)
                if d < best_d:
                    best_d = d
                    nearest = other
            if nearest is not None and best_d > 0.0:
                self.x += ((nearest.x - self.x) / best_d) * self.move_speed * dt
                self.y += ((nearest.y - self.y) / best_d) * self.move_speed * dt
                if best_d <= self.radius + nearest.radius + 10.0 and self.attack_cd_timer <= 0.0:
                    self.attack_cd_timer = 0.55
                    if nearest.take_damage(max(12.0, self.contact_damage * 0.8), self.x, self.y, from_player=False):
                        self.killed_by_confusion.append(nearest)
                self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                return (False, 0.0, None)

        dist_player = 99999.0 if player_invisible else math.hypot(player_x - self.x, player_y - self.y)

        if self.species == "deer":
            if dist_player < 210.0 and dist_player > 0.0:
                self.x += ((self.x - player_x) / dist_player) * self.move_speed * dt
                self.y += ((self.y - player_y) / dist_player) * self.move_speed * dt
            else:
                self._step_patrol(dt, 0.45)
            self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
            return (False, 0.0, None)

        # Wild beast exclusion ring around Camp
        dist_to_camp = math.hypot(self.x - camp_x, self.y - camp_y)
        if not self.is_raider and dist_to_camp < camp_courtyard_radius + 45.0:
            away_x = (self.x - camp_x) / max(1.0, dist_to_camp)
            away_y = (self.y - camp_y) / max(1.0, dist_to_camp)
            self.x += away_x * self.move_speed * dt
            self.y += away_y * self.move_speed * dt
            self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
            return (False, 0.0, None)

        tgt_mode, tgt_dist, tx, ty, tgt_obj = self._pick_nearest_unit_or_structure(
            player_x,
            player_y,
            player_invisible,
            camp_x,
            camp_y,
            camp_courtyard_radius,
            walls,
            towers,
            companions,
        )

        # Boss multi-mode combat state machine (Alpha / Beta / Gamma / Delta / Omega)
        if self.is_boss:
            # Omega HP threshold minion summons (70% & 35% HP)
            if self.species == "omega_boss":
                hp_frac = self.hp / max(1.0, self.max_hp)
                if not self.summon_70_done and hp_frac <= 0.70:
                    self.summon_70_done = True
                    self.pending_summons = 3
                elif not self.summon_35_done and hp_frac <= 0.35:
                    self.summon_35_done = True
                    self.pending_summons = 3

            if self.frost_nova_windup > 0.0:
                self.frost_nova_windup -= dt
                if self.frost_nova_windup <= 0.0:
                    # Record Frost Nova center BEFORE backstepping so damage & VFX match the telegraph ring
                    self.pending_frost_nova = True
                    self.pending_frost_nova_pos = (self.x, self.y)
                    # Backstep away from target after releasing Frost Nova
                    dx_b = self.x - tx
                    dy_b = self.y - ty
                    db = math.hypot(dx_b, dy_b)
                    if db > 0.0:
                        self.x += (dx_b / db) * 78.0
                        self.y += (dy_b / db) * 78.0
                        self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                return (False, 0.0, None)

            if self.frost_fan_windup > 0.0:
                self.frost_fan_windup -= dt
                if self.frost_fan_windup <= 0.0:
                    self.pending_frost_bolts = [self.frost_fan_angle + (i - 2) * 0.24 for i in range(5)]
                return (False, 0.0, None)

            if self.root_windup > 0.0:
                self.root_windup -= dt
                if self.root_windup <= 0.0:
                    self.pending_root_snare = (self.root_target_x, self.root_target_y)
                return (False, 0.0, None)

            if self.slam_windup_timer > 0.0:
                self.slam_windup_timer -= dt
                if self.slam_windup_timer <= 0.0:
                    if self.species == "omega_boss":
                        self.pending_thorns = [i * (math.tau / 12.0) for i in range(12)]
                    return (True, 0.0, None)
                return (False, 0.0, None)

            if self.barrage_windup > 0.0:
                self.barrage_windup -= dt
                if self.barrage_windup <= 0.0:
                    self.pending_thorns = [i * (math.tau / 8.0) for i in range(8)]
                return (False, 0.0, None)

            if self.charge_windup > 0.0:
                self.charge_windup -= dt
                if self.charge_windup <= 0.0:
                    self.charge_active = 0.48
                return (False, 0.0, None)

            if self.charge_active > 0.0:
                self.charge_active -= dt
                self.x += self.vx * dt
                self.y += self.vy * dt
                if tgt_mode == "companion" and tgt_obj is not None and tgt_dist <= self.radius + getattr(tgt_obj, "radius", 14.0) + 10.0 and self.attack_cd_timer <= 0.0:
                    self.attack_cd_timer = 0.72
                    self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                    return (False, self.contact_damage, tgt_obj)
                self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                return (False, 0.0, None)

            if tgt_mode != "none" and (tgt_dist <= self.sight_radius or self.is_raider):
                dx = tx - self.x
                dy = ty - self.y
                d = math.hypot(dx, dy)
                self.mode_timer -= dt
                if self.mode_timer <= 0.0:
                    mode_cd = {1: 1.25, 2: 1.05, 3: 0.88, 4: 0.92, 5: 0.95}
                    self.mode_timer = mode_cd.get(self.boss_tier, 0.90)
                    if self.species == "delta_boss":
                        if d <= 155.0:
                            self.frost_nova_windup = 0.50
                            return (False, 0.0, None)
                        if d > 135.0 and random.random() < 0.65:
                            self.frost_fan_angle = math.atan2(dy, dx)
                            self.frost_fan_windup = 0.42
                            return (False, 0.0, None)
                    elif self.species == "omega_boss":
                        if d <= 215.0 and random.random() < 0.52:
                            self.slam_windup_timer = 0.55
                            return (False, 0.0, None)
                        if d > 95.0:
                            self.root_target_x = tx
                            self.root_target_y = ty
                            self.root_windup = 0.65
                            return (False, 0.0, None)
                    else:
                        if self.boss_tier >= 3 and d > 180.0 and random.random() < 0.44:
                            self.barrage_windup = 0.40
                            return (False, 0.0, None)
                        if self.boss_tier >= 2 and d <= 165.0:
                            self.slam_windup_timer = 0.45
                            return (False, 0.0, None)
                    if d > 110.0 and d > 0.0:
                        self.vx = (dx / d) * max(435.0, self.move_speed * 2.75)
                        self.vy = (dy / d) * max(435.0, self.move_speed * 2.75)
                        self.charge_windup = 0.36
                        return (False, 0.0, None)

        # Standard / Raider Nearest-Unit Chase & Attack
        can_engage = tgt_mode != "none" and (self.is_raider or self.taunt_timer > 0.0 or tgt_dist <= self.sight_radius)
        if can_engage:
            dx = tx - self.x
            dy = ty - self.y
            d = math.hypot(dx, dy)
            stop_dist = 18.0 if tgt_mode in ("player", "companion") else 20.0
            if d > stop_dist and d > 0.0:
                self.x += (dx / d) * self.move_speed * dt
                self.y += (dy / d) * self.move_speed * dt

            if tgt_mode == "companion" and tgt_obj is not None:
                comp_r = getattr(tgt_obj, "radius", 14.0)
                if d <= self.radius + comp_r + 8.0 and self.attack_cd_timer <= 0.0:
                    self.attack_cd_timer = 0.95
                    self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                    return (False, self.contact_damage, tgt_obj)
            elif tgt_mode in ("wall", "tower") and tgt_obj is not None:
                if d <= self.radius + 22.0 and self.attack_cd_timer <= 0.0:
                    self.attack_cd_timer = 0.9
                    self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                    return (False, self.contact_damage, tgt_obj)
            elif tgt_mode == "furnace":
                if d <= self.radius + 46.0 and self.attack_cd_timer <= 0.0:
                    self.attack_cd_timer = 0.95
                    self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
                    return (False, self.contact_damage, "FURNACE")
        else:
            self._step_patrol(dt, 0.55)

        self._clamp_to_ring(max_unlocked_radius, camp_courtyard_radius)
        return (False, 0.0, None)

    def _step_patrol(self, dt: float, speed_factor: float) -> None:
        self.patrol_timer -= dt
        if self.patrol_timer <= 0.0:
            self.patrol_timer = random.uniform(1.4, 3.0)
            self.patrol_angle += random.uniform(-1.5, 1.5)
        self.x += math.cos(self.patrol_angle) * (self.move_speed * speed_factor) * dt
        self.y += math.sin(self.patrol_angle) * (self.move_speed * speed_factor) * dt

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float) -> None:
        if not self.alive:
            return
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        r = int(self.radius)

        if self.slam_windup_timer > 0.0:
            slam_r = int(self.slam_radius)
            max_w = 0.55 if self.species == "omega_boss" else 0.45
            fill_r = max(8, int(slam_r * (1.0 - self.slam_windup_timer / max_w)))
            pygame.draw.circle(surface, (239, 68, 68), (sx, sy), slam_r, 3)
            pygame.draw.circle(surface, (239, 68, 68), (sx, sy), fill_r, 2)
        elif self.frost_nova_windup > 0.0:
            fn_r = int(self.frost_nova_radius)
            fill_r = max(8, int(fn_r * (1.0 - self.frost_nova_windup / 0.50)))
            pygame.draw.circle(surface, (56, 189, 248), (sx, sy), fn_r, 3)
            pygame.draw.circle(surface, (186, 230, 253), (sx, sy), fill_r, 2)
        elif self.frost_fan_windup > 0.0:
            pygame.draw.circle(surface, (125, 211, 252), (sx, sy), r + 16, 3)
        elif self.barrage_windup > 0.0:
            pygame.draw.circle(surface, (192, 132, 252), (sx, sy), r + 18, 3)
        elif self.charge_windup > 0.0:
            pygame.draw.circle(surface, (249, 115, 22), (sx, sy), r + 12, 3)

        if self.root_windup > 0.0:
            rx = int(self.root_target_x - cam_x)
            ry = int(self.root_target_y - cam_y)
            r_fill = max(6, int(68 * (1.0 - self.root_windup / 0.65)))
            pygame.draw.circle(surface, (192, 132, 252), (rx, ry), 68, 3)
            pygame.draw.circle(surface, (239, 68, 68), (rx, ry), r_fill, 2)

        if self.is_boss and self.time_since_player_hit >= 6.0 and self.hp < self.max_hp:
            pygame.draw.circle(surface, (74, 222, 128), (sx, sy), r + 8, 2)

        pygame.draw.ellipse(surface, (12, 22, 16), (sx - int(r * 0.95), sy + int(r * 0.48), int(r * 1.9), max(8, int(r * 0.45))))

        if self.flash_timer > 0.0:
            col = (255, 255, 255)
        elif self.is_raider and not self.is_boss:
            col = (74, 56, 102)
        else:
            color_map = {
                "deer": (204, 152, 94),
                "boar": (126, 86, 66),
                "wolf": (114, 128, 148),
                "bear": (104, 68, 46),
                "alpha_boss": (136, 42, 22),
                "beta_boss": (96, 34, 144),
                "gamma_boss": (148, 24, 34),
                "delta_boss": (28, 92, 138),
                "omega_boss": (56, 36, 68),
            }
            col = color_map.get(self.species, (140, 100, 70))

        hi_col = (min(255, col[0] + 34), min(255, col[1] + 34), min(255, col[2] + 34))
        dark_col = (max(0, col[0] - 32), max(0, col[1] - 32), max(0, col[2] - 32))

        outline_col = (
            (254, 240, 138)
            if self.stunned_timer > 0.0
            else (
                (232, 121, 249)
                if self.confused_timer > 0.0
                else ((248, 113, 113) if self.is_raider else (32, 22, 16))
            )
        )

        # Species-specific layered silhouettes, facial features, tails & Boss crowns
        if self.is_boss:
            if self.species == "delta_boss":
                # Frostfeather Owl King: sweeping ice wings, frost plumes, glowing cyan eyes & beak
                wing_col = (56, 142, 198)
                pygame.draw.polygon(surface, wing_col, [(sx - r + 6, sy - 10), (sx - r - 26, sy - 22), (sx - r - 18, sy + 16), (sx - 8, sy + 14)])
                pygame.draw.polygon(surface, wing_col, [(sx + r - 6, sy - 10), (sx + r + 26, sy - 22), (sx + r + 18, sy + 16), (sx + 8, sy + 14)])
                pygame.draw.circle(surface, col, (sx, sy), r)
                pygame.draw.circle(surface, hi_col, (sx - 5, sy - 5), max(8, int(r * 0.65)))
                pygame.draw.circle(surface, (186, 230, 253), (sx, sy), r, 3)
                pygame.draw.circle(surface, (12, 24, 38), (sx - 12, sy - 7), 7)
                pygame.draw.circle(surface, (12, 24, 38), (sx + 12, sy - 7), 7)
                pygame.draw.circle(surface, (125, 211, 252), (sx - 12, sy - 7), 4)
                pygame.draw.circle(surface, (125, 211, 252), (sx + 12, sy - 7), 4)
                pygame.draw.polygon(surface, (250, 204, 21), [(sx - 6, sy + 1), (sx + 6, sy + 1), (sx, sy + 12)])
                crown_col = (125, 211, 252)
            elif self.species == "omega_boss":
                # Primordial Blightwood Ancient: gnarled root tendrils, dark bark core & glowing violet-emerald eyes
                for i in range(10):
                    ang = (i / 10.0) * math.tau
                    mx = int(sx + math.cos(ang) * (r + 8))
                    my = int(sy + math.sin(ang) * (r + 8))
                    pygame.draw.line(surface, (92, 42, 114), (sx, sy), (mx, my), 6)
                    pygame.draw.circle(surface, (134, 25, 143), (mx, my), 7)
                pygame.draw.circle(surface, col, (sx, sy), r)
                pygame.draw.circle(surface, hi_col, (sx - 7, sy - 7), max(10, int(r * 0.62)))
                pygame.draw.circle(surface, (192, 132, 252), (sx, sy), r, 4)
                pygame.draw.ellipse(surface, (18, 10, 24), (sx - 20, sy - 11, 14, 9))
                pygame.draw.ellipse(surface, (18, 10, 24), (sx + 6, sy - 11, 14, 9))
                pygame.draw.circle(surface, (74, 222, 128), (sx - 13, sy - 7), 4)
                pygame.draw.circle(surface, (74, 222, 128), (sx + 13, sy - 7), 4)
                pygame.draw.polygon(surface, (192, 132, 252), [(sx - 11, sy + 10), (sx - 6, sy + 20), (sx - 1, sy + 10)])
                pygame.draw.polygon(surface, (192, 132, 252), [(sx + 1, sy + 10), (sx + 6, sy + 20), (sx + 11, sy + 10)])
                crown_col = (192, 132, 252)
            else:
                # Alpha / Beta / Gamma spiky mane & eyes
                mane_col = (92, 24, 14) if self.species == "alpha_boss" else ((64, 18, 98) if self.species == "beta_boss" else (68, 12, 22))
                for i in range(8):
                    ang = (i / 8.0) * math.tau
                    mx = int(sx + math.cos(ang) * (r + 5))
                    my = int(sy + math.sin(ang) * (r + 5))
                    pygame.draw.circle(surface, mane_col, (mx, my), 10)
                pygame.draw.circle(surface, col, (sx, sy), r)
                pygame.draw.circle(surface, hi_col, (sx - 6, sy - 6), max(8, int(r * 0.65)))
                pygame.draw.circle(surface, outline_col, (sx, sy), r, 3)

                eye_col = (254, 240, 138) if self.species == "alpha_boss" else ((232, 121, 249) if self.species == "beta_boss" else (255, 92, 92))
                pygame.draw.ellipse(surface, (20, 12, 16), (sx - 16, sy - 9, 11, 7))
                pygame.draw.ellipse(surface, (20, 12, 16), (sx + 5, sy - 9, 11, 7))
                pygame.draw.circle(surface, eye_col, (sx - 10, sy - 6), 3)
                pygame.draw.circle(surface, eye_col, (sx + 10, sy - 6), 3)
                pygame.draw.polygon(surface, (248, 250, 252), [(sx - 9, sy + 7), (sx - 6, sy + 15), (sx - 3, sy + 7)])
                pygame.draw.polygon(surface, (248, 250, 252), [(sx + 3, sy + 7), (sx + 6, sy + 15), (sx + 9, sy + 7)])
                crown_col = (
                    (250, 204, 21)
                    if self.species == "alpha_boss"
                    else ((192, 132, 252) if self.species == "beta_boss" else (248, 113, 113))
                )

            pts = [
                (sx - 18, sy - r + 5),
                (sx - 11, sy - r - 14),
                (sx - 4, sy - r - 3),
                (sx, sy - r - 17),
                (sx + 4, sy - r - 3),
                (sx + 11, sy - r - 14),
                (sx + 18, sy - r + 5),
            ]
            pygame.draw.polygon(surface, crown_col, pts)
            pygame.draw.polygon(surface, (30, 27, 75), pts, 2)
        elif self.species == "deer":
            # Graceful Deer with cream chest, white tail, branched antlers & bright eyes
            pygame.draw.circle(surface, (248, 244, 232), (sx - r + 2, sy + 4), 5)
            pygame.draw.circle(surface, col, (sx, sy), r)
            pygame.draw.circle(surface, hi_col, (sx - 3, sy - 4), max(5, int(r * 0.6)))
            pygame.draw.ellipse(surface, (245, 228, 196), (sx - 7, sy + 2, 14, 10))
            pygame.draw.circle(surface, outline_col, (sx, sy), r, 2)
            # Branched antlers
            pygame.draw.line(surface, (120, 76, 38), (sx - 5, sy - 13), (sx - 12, sy - 25), 3)
            pygame.draw.line(surface, (120, 76, 38), (sx - 9, sy - 20), (sx - 15, sy - 19), 2)
            pygame.draw.line(surface, (120, 76, 38), (sx + 5, sy - 13), (sx + 12, sy - 25), 3)
            pygame.draw.line(surface, (120, 76, 38), (sx + 9, sy - 20), (sx + 15, sy - 19), 2)
            pygame.draw.circle(surface, (22, 18, 16), (sx - 5, sy - 4), 2)
            pygame.draw.circle(surface, (22, 18, 16), (sx + 5, sy - 4), 2)
            pygame.draw.circle(surface, (255, 255, 255), (sx - 6, sy - 5), 1)
            pygame.draw.circle(surface, (255, 255, 255), (sx + 4, sy - 5), 1)
            pygame.draw.circle(surface, (58, 36, 24), (sx, sy + 2), 3)
        elif self.species == "wolf":
            # Sleek Wolf with pointed ears, silver muzzle & fierce eyes
            pygame.draw.polygon(surface, col, [(sx - 15, sy - 8), (sx - 9, sy - 26), (sx - 2, sy - 14)])
            pygame.draw.polygon(surface, (226, 168, 178), [(sx - 12, sy - 11), (sx - 9, sy - 21), (sx - 5, sy - 14)])
            pygame.draw.polygon(surface, col, [(sx + 15, sy - 8), (sx + 9, sy - 26), (sx + 2, sy - 14)])
            pygame.draw.polygon(surface, (226, 168, 178), [(sx + 12, sy - 11), (sx + 9, sy - 21), (sx + 5, sy - 14)])
            pygame.draw.circle(surface, col, (sx, sy), r)
            pygame.draw.circle(surface, hi_col, (sx - 3, sy - 4), max(6, int(r * 0.6)))
            pygame.draw.ellipse(surface, (214, 222, 232), (sx - 8, sy + 1, 16, 10))
            pygame.draw.circle(surface, outline_col, (sx, sy), r, 2)
            w_eye = (255, 78, 78) if self.is_raider else (250, 204, 21)
            pygame.draw.circle(surface, (18, 18, 22), (sx - 6, sy - 4), 3)
            pygame.draw.circle(surface, (18, 18, 22), (sx + 6, sy - 4), 3)
            pygame.draw.circle(surface, w_eye, (sx - 6, sy - 4), 2)
            pygame.draw.circle(surface, w_eye, (sx + 6, sy - 4), 2)
            pygame.draw.circle(surface, (24, 24, 28), (sx, sy + 4), 3)
        elif self.species == "boar":
            # Stocky Boar with bristled ridge, pink snout, curved tusks & fierce eyes
            pygame.draw.circle(surface, col, (sx, sy), r)
            pygame.draw.ellipse(surface, dark_col, (sx - 6, sy - r + 2, 12, 14))
            pygame.draw.circle(surface, outline_col, (sx, sy), r, 2)
            pygame.draw.ellipse(surface, (224, 152, 146), (sx - 8, sy + 1, 16, 10))
            pygame.draw.circle(surface, (92, 48, 44), (sx - 3, sy + 6), 2)
            pygame.draw.circle(surface, (92, 48, 44), (sx + 3, sy + 6), 2)
            pygame.draw.polygon(surface, (248, 240, 224), [(sx - 10, sy + 6), (sx - 18, sy - 4), (sx - 7, sy + 1)])
            pygame.draw.polygon(surface, (248, 240, 224), [(sx + 10, sy + 6), (sx + 18, sy - 4), (sx + 7, sy + 1)])
            b_eye = (255, 84, 84) if self.is_raider else (254, 240, 138)
            pygame.draw.circle(surface, b_eye, (sx - 7, sy - 5), 2)
            pygame.draw.circle(surface, b_eye, (sx + 7, sy - 5), 2)
        elif self.species == "bear":
            # Broad Grizzly Bear with rounded ears, tan snout, crescent chest & claws
            pygame.draw.circle(surface, col, (sx - 19, sy - 17), 9)
            pygame.draw.circle(surface, dark_col, (sx - 19, sy - 17), 5)
            pygame.draw.circle(surface, col, (sx + 19, sy - 17), 9)
            pygame.draw.circle(surface, dark_col, (sx + 19, sy - 17), 5)
            pygame.draw.circle(surface, col, (sx, sy), r)
            pygame.draw.circle(surface, hi_col, (sx - 5, sy - 6), max(8, int(r * 0.6)))
            pygame.draw.arc(surface, (214, 174, 132), pygame.Rect(sx - 14, sy + 6, 28, 16), math.pi + 0.3, math.tau - 0.3, 3)
            pygame.draw.ellipse(surface, (192, 146, 106), (sx - 10, sy - 1, 20, 13))
            pygame.draw.circle(surface, outline_col, (sx, sy), r, 3)
            pygame.draw.circle(surface, (30, 20, 16), (sx, sy + 3), 4)
            br_eye = (255, 84, 84) if self.is_raider else (24, 18, 14)
            pygame.draw.circle(surface, br_eye, (sx - 9, sy - 7), 3)
            pygame.draw.circle(surface, br_eye, (sx + 9, sy - 7), 3)
        else:
            pygame.draw.circle(surface, col, (sx, sy), r)
            pygame.draw.circle(surface, outline_col, (sx, sy), r, 3)

        # Crowd-control status indicators above head
        if self.stunned_timer > 0.0:
            pygame.draw.ellipse(surface, (254, 240, 138), (sx - 14, sy - r - 10, 28, 8), 2)
        elif self.confused_timer > 0.0:
            pygame.draw.circle(surface, (232, 121, 249), (sx, sy - r - 8), 7, 2)

        if self.hp < self.max_hp or self.is_boss:
            w = 60 if self.is_boss else 38
            ratio = max(0.0, self.hp / max(1.0, self.max_hp))
            bar_y = sy - r - 18 if self.is_boss else sy - r - 14
            pygame.draw.rect(surface, (14, 22, 17), (sx - w // 2 - 1, bar_y - 1, w + 2, 7), border_radius=2)
            pygame.draw.rect(surface, C_GOLD if self.is_boss else C_RED_HP, (sx - w // 2, bar_y, int(w * ratio), 5))


class EquipmentChest:
    """Wild equipment chest found in rings 2..10; opens via short proximity channel."""

    _AURA_CACHE: Dict[Tuple[str, int], pygame.Surface] = {}
    _AURA_CACHE_MAX_SIZE: int = 32

    def __init__(
        self,
        x: float,
        y: float,
        ring: int,
        rarity: str = "rare",
        open_required: float = 0.55,
    ) -> None:
        self.x: float = float(x)
        self.y: float = float(y)
        self.ring: int = int(ring)
        self.rarity: str = rarity if rarity in CHEST_RARITIES else "rare"
        self.opened: bool = False
        self.open_timer: float = 0.0
        self.open_required: float = float(open_required)
        self.bob_phase: float = random.uniform(0.0, math.tau)
        self.radius: float = 18.0

    def to_dict(self) -> Dict[str, object]:
        return {
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "ring": self.ring,
            "rarity": self.rarity,
            "opened": self.opened,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "EquipmentChest":
        ring = max(2, min(len(RING_BANDS), int(data.get("ring", 2))))
        chest = cls(
            x=float(data.get("x", CAMP_CENTER_X + 420.0)),
            y=float(data.get("y", CAMP_CENTER_Y)),
            ring=ring,
            rarity=str(data.get("rarity", "rare")),
        )
        chest.opened = bool(data.get("opened", False))
        if chest.opened:
            chest.open_timer = chest.open_required
        return chest

    @classmethod
    def _get_aura_surface(
        cls,
        rarity: str,
        aura_r: int,
        r_col: Tuple[int, int, int],
    ) -> Tuple[pygame.Surface, int]:
        q_radius = max(16, (int(aura_r) // 2) * 2)
        key = (rarity, q_radius)
        aura_surf = cls._AURA_CACHE.get(key)
        acx = q_radius + 4
        if aura_surf is None:
            if len(cls._AURA_CACHE) >= cls._AURA_CACHE_MAX_SIZE:
                cls._AURA_CACHE.clear()
            size = q_radius * 2 + 8
            aura_surf = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(aura_surf, (r_col[0], r_col[1], r_col[2], 36), (acx, acx), q_radius)
            pygame.draw.circle(aura_surf, (r_col[0], r_col[1], r_col[2], 145), (acx, acx), q_radius, 2)
            cls._AURA_CACHE[key] = aura_surf
        return aura_surf, acx

    def update_opening(self, dt: float, player) -> bool:
        """Advance opening progress while player is within 46px; return True on unlock."""
        if self.opened:
            return False
        dist = math.hypot(player.x - self.x, player.y - self.y)
        if dist <= 46.0:
            self.open_timer += dt
            if self.open_timer >= self.open_required:
                self.opened = True
                self.open_timer = self.open_required
                return True
        else:
            self.open_timer = max(0.0, self.open_timer - dt * 1.6)
        return False

    def draw(self, surface: pygame.Surface, cam_x: float, cam_y: float, elapsed: float = 0.0) -> None:
        sx = int(self.x - cam_x)
        sy = int(self.y - cam_y)
        rarity_cfg = CHEST_RARITIES.get(self.rarity, CHEST_RARITIES["rare"])
        r_col = rarity_cfg["color"]

        # Ground shadow
        pygame.draw.ellipse(surface, (13, 25, 17), (sx - 18, sy + 7, 36, 11))

        if self.opened:
            # Empty opened chest
            pygame.draw.rect(surface, (68, 46, 30), (sx - 14, sy - 6, 28, 16), border_radius=3)
            pygame.draw.rect(surface, (36, 24, 16), (sx - 14, sy - 6, 28, 16), 2, border_radius=3)
            pygame.draw.rect(surface, (42, 30, 22), (sx - 12, sy - 4, 24, 6))
            pygame.draw.rect(surface, (86, 62, 42), (sx - 14, sy - 13, 28, 7), border_radius=2)
            pygame.draw.rect(surface, (48, 34, 24), (sx - 14, sy - 13, 28, 7), 1, border_radius=2)
            return

        pulse = math.sin(elapsed * 4.2 + self.bob_phase)
        bob = int(round(pulse * 2.0))

        # Outer rarity glow aura (cached by rarity and quantized even radius)
        aura_r = int(22 + pulse * 3.0)
        aura_surf, acx = self._get_aura_surface(self.rarity, aura_r, r_col)
        surface.blit(aura_surf, (sx - acx, sy + bob - acx))

        # Chest body & rarity trim
        body_rect = (sx - 15, sy - 10 + bob, 30, 20)
        pygame.draw.rect(surface, (112, 68, 34), body_rect, border_radius=4)
        pygame.draw.rect(surface, (148, 92, 44), (sx - 15, sy - 10 + bob, 30, 9), border_radius=3)
        pygame.draw.line(surface, (46, 28, 16), (sx - 14, sy - 1 + bob), (sx + 14, sy - 1 + bob), 2)
        pygame.draw.rect(surface, r_col, body_rect, 2, border_radius=4)

        # Center lock clasp
        pygame.draw.rect(surface, C_GOLD, (sx - 3, sy - 4 + bob, 6, 7), border_radius=1)
        pygame.draw.rect(surface, (46, 28, 16), (sx - 3, sy - 4 + bob, 6, 7), 1, border_radius=1)

        # Opening progress bar
        if self.open_timer > 0.0:
            bw = 42
            ratio = max(0.0, min(1.0, self.open_timer / max(0.01, self.open_required)))
            bx = sx - bw // 2
            by = sy - 24 + bob
            pygame.draw.rect(surface, (12, 18, 15), (bx - 1, by - 1, bw + 2, 7), border_radius=2)
            pygame.draw.rect(surface, r_col, (bx, by, max(2, int(bw * ratio)), 5), border_radius=2)
