"""Main Game controller coordinating the 4-stage OOP game loop for Forest Adventure."""

import math
import random
from typing import Dict, List, Optional

import pygame

from .camp import Camp
from .companion import LumberjackWorker, MercenaryCompanion
from .defense import Projectile
from .fog import FOG_GRID_DIM, FogOfWar
from .particle import ParticleSystem
from .player import Player
from .resource import AnimalEntity, DroppedItem, EquipmentChest, TreeNode
from .save_manager import SaveManager
from .settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    CHEST_RARITIES,
    C_GOLD,
    DIFFICULTY_LEVELS,
    DIFFICULTY_ORDER,
    FPS,
    HERO_CLASSES,
    HERO_CLASS_ORDER,
    MAGE_ORB_PROJECTILE_KINDS,
    RING_BANDS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TITLE,
    WORLD_HEIGHT,
    WORLD_RADIUS,
    WORLD_WIDTH,
    get_camp_heal_per_sec,
    get_max_lumberjacks,
    get_ring_at_point,
    get_tower_stats,
    night_wave_scaling,
    roll_chest_equipment,
    roll_chest_rarity,
    should_drop_orb_chest,
)
from .sound_manager import SoundManager
from .ui_hud import HUDRenderer
from .world_map import DayNightCycle, WorldMap


class Game:
    """Orchestrates TITLE, PLAYING, PAUSED, and GAMEOVER states across modular OOP entities."""

    def __init__(self) -> None:
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
        pygame.init()
        self.is_fullscreen: bool = False
        self.windowed_size = (SCREEN_WIDTH, SCREEN_HEIGHT)
        self.screen = self._create_display(fullscreen=False)
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.sound = SoundManager()
        self.saver = SaveManager()
        self.hud = HUDRenderer()

        self.selected_class: str = "warrior"
        self.selected_class_p2: str = "mage"
        self.two_player_mode: bool = False
        self.difficulty: str = "normal"
        self.world_map = WorldMap()
        self.fog = FogOfWar()
        self.day_cycle = DayNightCycle()
        self.player = Player(self.selected_class, player_id=1)
        self.player2: Optional[Player] = None
        self.camp = Camp()
        self.particles = ParticleSystem()

        self.trees: List[TreeNode] = []
        self.animals: List[AnimalEntity] = []
        self.chests: List[EquipmentChest] = []
        self.drops: List[DroppedItem] = []
        self.projectiles: List[Projectile] = []
        self.mercenaries: List[MercenaryCompanion] = []
        self.lumberjacks: List[LumberjackWorker] = []

        self.state: str = "TITLE"
        self.title_screen: str = "MAIN"
        self.show_settings_modal: bool = False
        self.show_skill_preview: bool = False
        self.outcome: str = "none"
        self.defeat_reason: str = "none"
        self.endless_mode: bool = False
        self.running: bool = True
        self.elapsed: float = 0.0
        self.cam_x: float = float(CAMP_CENTER_X - SCREEN_WIDTH // 2)
        self.cam_y: float = float(CAMP_CENTER_Y - SCREEN_HEIGHT // 2)

        self.score: int = 0
        self.best_wave: int = 0
        self.bosses_slain: int = 0
        self.toast_text: Optional[str] = None
        self.toast_timer: float = 0.0
        self.raid_alert_timer: float = 0.0
        self.furnace_under_attack_timer: float = 0.0
        self.skill_vfxs: List[Dict[str, object]] = []
        self._skill_preview_cache: Dict[tuple, pygame.Surface] = {}
        self._skill_vfx_cache: Dict[tuple, pygame.Surface] = {}
        self.show_tutorial_modal: bool = False
        self.tutorial_dismissed: bool = False
        self.tutorial_step: int = 0
        self.tutorial_used_dash: bool = False
        self.tutorial_used_skill: bool = False

        self._populate_world()

    def _create_display(self, fullscreen: bool) -> pygame.Surface:
        if fullscreen:
            try:
                return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except pygame.error:
                return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        w, h = self.windowed_size
        try:
            return pygame.display.set_mode((w, h), pygame.RESIZABLE)
        except pygame.error:
            return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    def _active_players(self) -> List[Player]:
        return [self.player, self.player2] if self.player2 is not None else [self.player]

    def _get_2p_leash_bounds(self) -> tuple:
        view_w, view_h = self.screen.get_size()
        return max(560.0, float(view_w) - 160.0), max(420.0, float(view_h) - 170.0)

    def _nearest_living_player(
        self,
        x: float,
        y: float,
        predicate=None,
        default: Optional[Player] = None,
    ) -> Optional[Player]:
        best: Optional[Player] = None
        best_d2: float = float("inf")
        for pl in self._active_players():
            if pl.is_downed:
                continue
            if predicate is not None and not predicate(pl):
                continue
            dx = pl.x - x
            dy = pl.y - y
            d2 = dx * dx + dy * dy
            if d2 < best_d2:
                best_d2 = d2
                best = pl
        return best if best is not None else default

    def _get_skill_vfx_surface(self, w: int, h: int) -> pygame.Surface:
        cache = getattr(self, "_skill_vfx_cache", None)
        if cache is None:
            cache = {}
            self._skill_vfx_cache = cache
        key = (max(1, w), max(1, h))
        surf = cache.get(key)
        if surf is None:
            if len(cache) >= 16:
                cache.clear()
            surf = pygame.Surface(key, pygame.SRCALPHA)
            cache[key] = surf
        surf.fill((0, 0, 0, 0))
        return surf

    def _sync_p2_upgrades(self) -> None:
        if self.player2 is None:
            return
        prev_hp1 = self.player.max_hp
        prev_hp2 = self.player2.max_hp
        for attr in ("weapon_level", "armor_level", "backpack_level", "boots_level", "boost_level"):
            val = max(getattr(self.player, attr), getattr(self.player2, attr))
            setattr(self.player, attr, val)
            setattr(self.player2, attr, val)
        diff1 = self.player.max_hp - prev_hp1
        if diff1 > 0.0 and not self.player.is_downed:
            self.player.heal(diff1)
        diff2 = self.player2.max_hp - prev_hp2
        if diff2 > 0.0 and not self.player2.is_downed:
            self.player2.heal(diff2)

    def _snap_camera_to_player(self) -> None:
        view_w, view_h = self.screen.get_size()
        active = self._active_players()
        players = [p for p in active if not p.is_downed] or active
        fx = sum(p.x for p in players) / len(players)
        fy = sum(p.y for p in players) / len(players)
        self.cam_x = max(0.0, min(float(max(0, WORLD_WIDTH - view_w)), fx - view_w * 0.5))
        self.cam_y = max(0.0, min(float(max(0, WORLD_HEIGHT - view_h)), fy - view_h * 0.5))

    def toggle_fullscreen(self) -> None:
        if not self.is_fullscreen:
            cur_w, cur_h = self.screen.get_size()
            if cur_w >= 800 and cur_h >= 600:
                self.windowed_size = (cur_w, cur_h)
        self.is_fullscreen = not self.is_fullscreen
        self.screen = self._create_display(self.is_fullscreen)
        self._snap_camera_to_player()
        w, h = self.screen.get_size()
        self._show_toast(f"已切換原生全螢幕 {w}×{h} (按 F11 退出)" if self.is_fullscreen else f"已切換視窗模式 {w}×{h}")

    def _populate_world(self) -> None:
        rng = random.Random(4409)
        self.trees.clear()
        self.animals.clear()
        self.chests.clear()
        self.drops.clear()
        self.projectiles.clear()
        self.mercenaries.clear()
        self.lumberjacks.clear()

        def ring_pt(min_r: float, max_r: float):
            ang = rng.uniform(0.0, math.tau)
            r = rng.uniform(min_r, max_r)
            return CAMP_CENTER_X + math.cos(ang) * r, CAMP_CENTER_Y + math.sin(ang) * r

        for a in (0.4, 1.3, 2.3, 3.5, 4.4, 5.5):
            self.trees.append(TreeNode(CAMP_CENTER_X + math.cos(a) * 305.0, CAMP_CENTER_Y + math.sin(a) * 305.0, 1, False))

        # Ring 2..10 balanced spawns
        for _ in range(18):
            self.trees.append(TreeNode(*ring_pt(385, 575), 1, False))
        for _ in range(6):
            self.animals.append(AnimalEntity(*ring_pt(390, 575), "deer", 380, 600))

        for i in range(20):
            self.trees.append(TreeNode(*ring_pt(630, 825), 2, i < 2))
        for _ in range(6):
            self.animals.append(AnimalEntity(*ring_pt(640, 825), "boar", 605, 850))

        for i in range(20):
            self.trees.append(TreeNode(*ring_pt(880, 1075), 2, i < 3))
        for _ in range(5):
            self.animals.append(AnimalEntity(*ring_pt(890, 1075), "boar", 855, 1100))
            self.animals.append(AnimalEntity(*ring_pt(900, 1080), "wolf", 855, 1100))

        for i in range(20):
            self.trees.append(TreeNode(*ring_pt(1130, 1335), 3, i < 4))
        for _ in range(8):
            self.animals.append(AnimalEntity(*ring_pt(1140, 1340), "wolf", 1105, 1360))
        self.animals.append(AnimalEntity(CAMP_CENTER_X + 870, CAMP_CENTER_Y + 870, "alpha_boss", 1105, 1360))

        for i in range(18):
            self.trees.append(TreeNode(*ring_pt(1390, 1590), 3, i < 4))
        for _ in range(6):
            self.animals.append(AnimalEntity(*ring_pt(1400, 1590), "bear", 1365, 1620))
        for _ in range(4):
            self.animals.append(AnimalEntity(*ring_pt(1400, 1590), "wolf", 1365, 1620))

        for i in range(18):
            self.trees.append(TreeNode(*ring_pt(1650, 1840), 4, i < 5))
        for _ in range(6):
            self.animals.append(AnimalEntity(*ring_pt(1650, 1840), "bear", 1625, 1870))
        self.animals.append(AnimalEntity(CAMP_CENTER_X - 1220, CAMP_CENTER_Y - 1220, "beta_boss", 1625, 1870))

        for i in range(18):
            self.trees.append(TreeNode(*ring_pt(1900, 2070), 4, i < 6))
        for _ in range(7):
            self.animals.append(AnimalEntity(*ring_pt(1900, 2070), "bear", 1875, 2110))
        self.animals.append(AnimalEntity(CAMP_CENTER_X + 1410, CAMP_CENTER_Y - 1410, "gamma_boss", 1875, 2110))

        # Ring 9: Frostfeather Spire (Delta Frostfeather Owl King, Lv.9)
        for i in range(16):
            self.trees.append(TreeNode(*ring_pt(2150, 2340), 4, i < 6))
        for _ in range(7):
            self.animals.append(AnimalEntity(*ring_pt(2150, 2340), "bear", 2125, 2365))
        self.animals.append(AnimalEntity(CAMP_CENTER_X - 1590, CAMP_CENTER_Y + 1590, "delta_boss", 2125, 2365))

        # Ring 10: Primordial Blightwood (Omega Blightwood Ancient, Lv.10)
        for i in range(16):
            self.trees.append(TreeNode(*ring_pt(2400, WORLD_RADIUS - 65), 4, i < 7))
        for _ in range(8):
            self.animals.append(AnimalEntity(*ring_pt(2400, WORLD_RADIUS - 70), "bear", 2375, WORLD_RADIUS - 30))
        self.animals.append(AnimalEntity(CAMP_CENTER_X + 1760, CAMP_CENTER_Y + 1760, "omega_boss", 2375, WORLD_RADIUS - 30))

    def _try_drop_orb_chest(self, target: AnimalEntity) -> Optional[EquipmentChest]:
        """Drop an equipment chest at target's location with probability when killed by a magic orb."""
        if target.species == "deer":
            return None
        if not should_drop_orb_chest(target.is_boss):
            return None
        ring = max(2, get_ring_at_point(target.x, target.y).ring)
        rarity = roll_chest_rarity(ring)
        chest = EquipmentChest(target.x, target.y, ring, rarity)
        self.chests.append(chest)
        r_cfg = CHEST_RARITIES.get(rarity, CHEST_RARITIES["rare"])
        r_col = r_cfg["color"]
        self.particles.emit_burst(target.x, target.y, r_col, count=14, speed=145.0, radius=4.0)
        self.particles.add_text(target.x, target.y - 28, f"法球掉落{r_cfg['zh_name']}寶箱!", r_col)
        self._show_toast(f"法球擊殺掉落【{r_cfg['zh_name']}裝備寶箱】！")
        return chest

    def _show_toast(self, text: str) -> None:
        self.toast_text = text
        self.toast_timer = 3.0

    def start_new_game(self) -> None:
        self.world_map = WorldMap()
        self.fog = FogOfWar()
        self.day_cycle = DayNightCycle()
        self.player = Player(self.selected_class, x=float(CAMP_CENTER_X + 94), y=float(CAMP_CENTER_Y + 30), player_id=1)
        self.player2 = (
            Player(self.selected_class_p2, x=float(CAMP_CENTER_X - 94), y=float(CAMP_CENTER_Y + 30), player_id=2)
            if self.two_player_mode
            else None
        )
        self.camp = Camp()
        self.particles = ParticleSystem()
        self._populate_world()
        self.outcome = "none"
        self.defeat_reason = "none"
        self.endless_mode = False
        self.score = 0
        self.best_wave = 0
        self.bosses_slain = 0
        self.toast_text = None
        self.toast_timer = 0.0
        self.raid_alert_timer = 0.0
        self.furnace_under_attack_timer = 0.0
        self.skill_vfxs.clear()
        self.show_tutorial_modal = False
        self.show_settings_modal = False
        self.tutorial_dismissed = False
        self.tutorial_step = 0
        self.tutorial_used_dash = False
        self.tutorial_used_skill = False
        self.state = "PLAYING"
        self._update_vision_sources()

    def _update_tutorial_progress(self) -> None:
        if self.tutorial_step >= 6:
            return
        prev = self.tutorial_step
        if self.tutorial_step == 0 and (
            any(pl.backpack_count > 0 for pl in self._active_players())
            or self.camp.total_wood_delivered + self.camp.total_meat_delivered > 0
        ):
            self.tutorial_step = 1
        if self.tutorial_step == 1 and (self.camp.total_wood_delivered + self.camp.total_meat_delivered > 0):
            self.tutorial_step = 2
        if self.tutorial_step == 2 and self.camp.level >= 2:
            self.tutorial_step = 3
        if self.tutorial_step == 3 and (self.camp.wall_level >= 2 or self.camp.tower_level >= 2):
            self.tutorial_step = 4
        if self.tutorial_step == 4 and self.tutorial_used_dash and self.tutorial_used_skill:
            self.tutorial_step = 5
        if self.tutorial_step == 5 and (
            self.camp.hired_lumberjacks > 0 or len(self.camp.hired_mercenaries) > 0
        ):
            self.tutorial_step = 6

        if self.tutorial_step > prev:
            if self.tutorial_step >= 6:
                self._show_toast("新手教學全部完成！隨時可按 [H] 查看完整攻略")
            else:
                self._show_toast(f"教學進度完成 ({self.tutorial_step}/6)！")

    def _get_tutorial_info(self) -> Optional[tuple]:
        if self.tutorial_dismissed or self.tutorial_step >= 6:
            return None
        step5_hint = (
            "P1: SPACE/Q · P2: RShift/斜線 衝刺與施放技能"
            if self.two_player_mode
            else "按 SPACE 衝刺無敵，並按 Q 施放職業主動技"
        )
        steps = (
            ("1. 採集資源", "用 WASD 靠近樹林自動砍樹，將木材裝進背包"),
            ("2. 返回營地卸貨", "走進熔爐旁的琥珀虛線圈，自動存入木材與生肉"),
            ("3. 升級營地熔爐", "站在「營地熔爐」踩點讀條升至 Lv.2，解鎖外環與設施"),
            ("4. 建造營地防線", "升級「圍牆防禦」或「箭塔防線」準備迎戰夜間獸潮"),
            ("5. 閃避與職業技", step5_hint),
            ("6. 招募營地夥伴", "站在「伐木工」或「傭兵」踩點招募幫手協助作戰"),
        )
        title, hint = steps[self.tutorial_step]
        return (self.tutorial_step + 1, len(steps), title, hint)

    def use_class_skill(self, actor: Optional[Player] = None) -> None:
        pl = actor if actor is not None else self.player
        if self.state != "PLAYING" or pl.is_downed or not pl.can_use_skill():
            return
        pl.skill_cooldown_left = pl.get_effective_skill_cooldown()
        self.tutorial_used_skill = True
        self.sound.play("skill")

        if pl.hero_class == "mage":
            for a in self.animals:
                if a.alive and a.species != "deer" and math.hypot(a.x - pl.x, a.y - pl.y) <= 300.0:
                    a.confused_timer = 2.0
            self.skill_vfxs.append({"kind": "mage", "x": pl.x, "y": pl.y, "angle": pl.facing_angle, "radius": 300.0, "timer": 0.75, "max_timer": 0.75, "color": (192, 132, 252)})
            self.particles.add_text(pl.x, pl.y - 36, "混亂迷霧!", (232, 121, 249))
        elif pl.hero_class == "archer":
            dmg = pl.attack_damage * 1.15
            for i in range(16):
                ang = pl.facing_angle - 1.1 + (i / 15.0) * 2.2
                self.projectiles.append(Projectile(pl.x, pl.y, ang, 560.0, dmg, "player_arrow", 0.85, 0.0, True))
            self.skill_vfxs.append({"kind": "archer", "x": pl.x, "y": pl.y, "angle": pl.facing_angle, "radius": 420.0, "timer": 0.45, "max_timer": 0.45, "color": (74, 222, 128)})
            self.sound.play("arrow")
            self.particles.add_text(pl.x, pl.y - 36, "萬箭齊發!", (134, 239, 172))
        elif pl.hero_class == "warrior":
            pl.heal(pl.max_hp * 0.2)
            for a in self.animals:
                if a.alive and a.species != "deer" and math.hypot(a.x - pl.x, a.y - pl.y) <= 235.0:
                    a.stunned_timer = 2.0
            self.skill_vfxs.append({"kind": "warrior", "x": pl.x, "y": pl.y, "angle": pl.facing_angle, "radius": 235.0, "timer": 0.65, "max_timer": 0.65, "color": C_GOLD})
            self.particles.add_text(pl.x, pl.y - 36, "戰吼震盪 +20%HP", C_GOLD)
        elif pl.hero_class == "assassin":
            pl.heal(pl.max_hp * 0.1)
            pl.invisible_timer = 2.0
            pl.assassin_buff_timer = 2.0
            pl.skill_active_timer = 2.0
            self.skill_vfxs.append({"kind": "assassin", "x": pl.x, "y": pl.y, "angle": pl.facing_angle, "radius": 95.0, "timer": 0.55, "max_timer": 0.55, "color": (244, 63, 94)})
            self.particles.add_text(pl.x, pl.y - 36, "暗影突襲 +10%HP", (253, 164, 175))
        elif pl.hero_class == "tank":
            pl.tank_buff_timer = 5.0
            pl.skill_active_timer = 5.0
            for a in self.animals:
                if a.alive and a.species != "deer" and math.hypot(a.x - pl.x, a.y - pl.y) <= 390.0:
                    a.taunt_timer = 5.0
                    a.taunt_x = pl.x
                    a.taunt_y = pl.y
            self.skill_vfxs.append({"kind": "tank", "x": pl.x, "y": pl.y, "angle": pl.facing_angle, "radius": 390.0, "timer": 0.75, "max_timer": 0.75, "color": (56, 189, 248)})
            self.particles.add_text(pl.x, pl.y - 36, "鋼鐵嘲諷 5s!", (125, 211, 252))

    def _update_vision_sources(self) -> None:
        max_r = self.world_map.get_unlocked_max_radius()
        p_vis = 290.0 if self.day_cycle.phase == "NIGHT" else 350.0
        sources = [
            (self.player.x, self.player.y, p_vis, None),
            (self.camp.x, self.camp.y, self.camp.perimeter_radius + 210.0, None),
        ]
        if self.player2 is not None:
            sources.append((self.player2.x, self.player2.y, p_vis, None))
        for t in self.camp.towers:
            if t.alive:
                sources.append((t.x, t.y, 170.0, max_r))
        for m in self.mercenaries:
            if not m.is_recovering:
                sources.append((m.x, m.y, 215.0, max_r))
        for lj in self.lumberjacks:
            if lj.state != "SHELTERED" and not lj.is_recovering:
                sources.append((lj.x, lj.y, 145.0, max_r))
        self.fog.update_vision_sources(sources)

    def _save_game(self) -> None:
        payload = {
            "player": self.player.to_dict(),
            "two_player_mode": self.two_player_mode,
            "player2": self.player2.to_dict() if self.player2 is not None else None,
            "camp": self.camp.to_dict(),
            "world_width": WORLD_WIDTH,
            "camp_center": [CAMP_CENTER_X, CAMP_CENTER_Y],
            "fog_grid_dim": FOG_GRID_DIM,
            "explored": self.fog.export_explored_indices(),
            "difficulty": self.difficulty,
            "day_number": self.day_cycle.day_number,
            "night_wave": self.day_cycle.night_wave,
            "cycle_time": round(self.day_cycle.cycle_time, 2),
            "phase": self.day_cycle.phase,
            "endless_mode": self.endless_mode,
            "best_wave": max(self.best_wave, self.day_cycle.night_wave),
            "score": self.score,
            "bosses_slain": self.bosses_slain,
            "tutorial_step": self.tutorial_step,
            "chests": [c.to_dict() for c in self.chests],
        }
        if self.saver.save(payload):
            self._show_toast("已儲存進度至本地 JSON")

    def load_saved_game(self) -> bool:
        data = self.saver.load()
        if not data:
            return False
        self.selected_class = str(data.get("player", {}).get("hero_class", "warrior"))
        self.two_player_mode = bool(data.get("two_player_mode", False))
        p2_data = data.get("player2")
        if self.two_player_mode and isinstance(p2_data, dict):
            self.selected_class_p2 = str(p2_data.get("hero_class", "mage"))
        saved_diff = str(data.get("difficulty", "normal"))
        self.difficulty = saved_diff if saved_diff in DIFFICULTY_LEVELS else "normal"
        self.start_new_game()
        saved_fog_dim = data.get("fog_grid_dim")
        saved_center = data.get("camp_center")
        if saved_fog_dim is None and data.get("world_width") is None:
            # Legacy 8-ring 4400x4400 save (CAMP_CENTER=2200, FOG_GRID_DIM=55)
            src_fog_dim = 55
            src_center = (2200.0, 2200.0)
        else:
            src_fog_dim = int(saved_fog_dim) if saved_fog_dim else FOG_GRID_DIM
            if isinstance(saved_center, (list, tuple)) and len(saved_center) == 2:
                src_center = (float(saved_center[0]), float(saved_center[1]))
            else:
                src_center = (float(CAMP_CENTER_X), float(CAMP_CENTER_Y))
        shift_x = float(CAMP_CENTER_X) - src_center[0]
        shift_y = float(CAMP_CENTER_Y) - src_center[1]

        self.player.load_dict(data.get("player", {}))
        self.player.x += shift_x
        self.player.y += shift_y
        if self.player2 is not None and isinstance(p2_data, dict):
            self.player2.load_dict(p2_data)
            self.player2.x += shift_x
            self.player2.y += shift_y
            self._sync_p2_upgrades()
        self.camp.load_dict(data.get("camp", {}))
        self.world_map.sync_unlocks(self.camp.level)
        for pl in self._active_players():
            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
        if self.camp.is_victory or bool(data.get("endless_mode", False)):
            self.endless_mode = True

        for idx, m_cls in enumerate(self.camp.hired_mercenaries):
            self.mercenaries.append(MercenaryCompanion(m_cls, idx, self.camp.x, self.camp.y))
        for idx in range(self.camp.hired_lumberjacks):
            self.lumberjacks.append(LumberjackWorker(idx, self.camp.x, self.camp.y))

        self.fog.import_explored_indices(
            data.get("explored"),
            source_grid_dim=src_fog_dim,
            source_center=src_center,
        )
        self.day_cycle.day_number = int(data.get("day_number", 1))
        self.day_cycle.night_wave = int(data.get("night_wave", 0))
        self.day_cycle.cycle_time = float(data.get("cycle_time", 0.0))
        saved_phase = str(data.get("phase", "DAY"))
        self.day_cycle.phase = saved_phase if saved_phase in ("DAY", "DUSK", "NIGHT") else "DAY"
        self.best_wave = int(data.get("best_wave", 0))
        self.score = int(data.get("score", 0))
        self.bosses_slain = int(data.get("bosses_slain", 0))
        self.tutorial_step = int(data.get("tutorial_step", 6 if self.camp.level >= 2 else 0))
        saved_chests = data.get("chests")
        if isinstance(saved_chests, list):
            self.chests = []
            for item in saved_chests:
                if isinstance(item, dict):
                    ch = EquipmentChest.from_dict(item)
                    ch.x += shift_x
                    ch.y += shift_y
                    self.chests.append(ch)
        self._snap_camera_to_player()
        self._update_vision_sources()
        self._show_toast("已讀取存檔！")
        return True

    def _spawn_night_raiders(self) -> None:
        wave = self.day_cycle.night_wave
        self.best_wave = max(self.best_wave, wave)
        scaling = night_wave_scaling(wave, self.camp.level, self.difficulty)
        diff_cfg = DIFFICULTY_LEVELS.get(self.difficulty, DIFFICULTY_LEVELS["normal"])
        self.raid_alert_timer = 5.0
        self.sound.play("howl")
        self._show_toast(f"[警戒] 第 {wave} 夜獸潮來襲！（{diff_cfg.zh_name} {diff_cfg.raider_mult:g}x）")

        spawn_r = min(WORLD_RADIUS - 70.0, max(580.0, self.camp.perimeter_radius + 460.0))
        rcount = int(scaling["raider_count"])
        dmg_mult = float(scaling["damage_mult"])
        for i in range(rcount):
            ang = (i / max(1, rcount)) * math.tau + random.uniform(-0.2, 0.2)
            rx = CAMP_CENTER_X + math.cos(ang) * spawn_r
            ry = CAMP_CENTER_Y + math.sin(ang) * spawn_r
            sp = "bear" if i % 4 == 3 else ("boar" if i % 3 == 2 else "wolf")
            self.animals.append(
                AnimalEntity(
                    rx,
                    ry,
                    sp,
                    20.0,
                    WORLD_RADIUS - 30.0,
                    True,
                    float(scaling["hp_mult"]),
                    float(scaling["speed_mult"]),
                    damage_mult=dmg_mult,
                )
            )

        boss_tier = str(scaling["boss_tier"])
        bcount = int(scaling["boss_count"])
        if boss_tier != "none" and bcount > 0:
            boss_spawn_r = min(WORLD_RADIUS - 40.0, spawn_r + 90.0)
            for b in range(bcount):
                ang = (b / bcount) * math.tau + 0.4
                rx = CAMP_CENTER_X + math.cos(ang) * boss_spawn_r
                ry = CAMP_CENTER_Y + math.sin(ang) * boss_spawn_r
                self.animals.append(
                    AnimalEntity(
                        rx,
                        ry,
                        boss_tier,
                        20.0,
                        WORLD_RADIUS - 30.0,
                        True,
                        float(scaling["hp_mult"]) * 0.85,
                        float(scaling["speed_mult"]),
                        damage_mult=dmg_mult,
                    )
                )

    def _handle_defeated(self, target, by_player: bool = True, kill_kind: str = "") -> None:
        for _ in range(target.drop_count):
            self.drops.append(DroppedItem(target.x, target.y, target.resource_type))
        if isinstance(target, TreeNode):
            if target.is_golden:
                self.drops.append(DroppedItem(target.x, target.y, "meat"))
                self.score += 80
            else:
                self.score += 15
        else:
            if by_player:
                for pl in self._active_players():
                    pl.on_enemy_killed()
            if target.is_boss:
                self.bosses_slain += 1
                boss_scores = {
                    "alpha_boss": 450,
                    "beta_boss": 750,
                    "gamma_boss": 1200,
                    "delta_boss": 1600,
                    "omega_boss": 2600,
                }
                self.score += boss_scores.get(target.species, 600)
                if target.species == "omega_boss":
                    rarity = "legendary" if random.random() < 0.65 else "epic"
                    chest = EquipmentChest(target.x, target.y, 10, rarity)
                    self.chests.append(chest)
                    r_col = CHEST_RARITIES[rarity]["color"]
                    self.particles.emit_burst(target.x, target.y, r_col, count=22, speed=175.0, radius=4.5)
                    self.particles.add_text(target.x, target.y - 32, f"古樹王掉落{CHEST_RARITIES[rarity]['zh_name']}寶箱!", r_col)
                    self._show_toast(f"擊敗 Omega 蝕林古樹王！必掉【{CHEST_RARITIES[rarity]['zh_name']}裝備寶箱】！")
                    return
            else:
                self.score += 30
            if kill_kind in MAGE_ORB_PROJECTILE_KINDS and isinstance(target, AnimalEntity):
                self._try_drop_orb_chest(target)

    def _handle_settings_click(self, opt_key: str) -> None:
        if opt_key == "mute":
            muted = self.sound.toggle_mute()
            self._show_toast("音效已靜音" if muted else "音效已開啟")
        elif opt_key == "fullscreen":
            self.toggle_fullscreen()
        elif opt_key == "difficulty":
            idx = DIFFICULTY_ORDER.index(self.difficulty) if self.difficulty in DIFFICULTY_ORDER else 1
            self.difficulty = DIFFICULTY_ORDER[(idx + 1) % len(DIFFICULTY_ORDER)]
            d_cfg = DIFFICULTY_LEVELS[self.difficulty]
            self._show_toast(f"預設難度已切換：{d_cfg.zh_name} ({d_cfg.raider_mult:g}x)")
        elif opt_key == "skill_preview":
            self.show_skill_preview = not self.show_skill_preview
            self._show_toast("技能範圍常駐預覽：開啟" if self.show_skill_preview else "技能範圍常駐預覽：關閉 (簡潔)")
        elif opt_key == "done":
            if self.show_settings_modal:
                self.show_settings_modal = False
            else:
                self.title_screen = "MAIN"

    def _process_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.VIDEORESIZE and not self.is_fullscreen:
                new_w = max(960, event.w)
                new_h = max(600, event.h)
                self.windowed_size = (new_w, new_h)
                self.screen = pygame.display.set_mode((new_w, new_h), pygame.RESIZABLE)
                self._snap_camera_to_player()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if self.show_tutorial_modal:
                    if self.hud.tutorial_close_rect.collidepoint(pos) or not self.hud.tutorial_box_rect.collidepoint(pos):
                        self.show_tutorial_modal = False
                    continue
                if self.show_settings_modal:
                    for opt_key, rect in self.hud.settings_rects.items():
                        if rect.collidepoint(pos):
                            self._handle_settings_click(opt_key)
                            break
                    continue
                if self.state == "TITLE":
                    if self.title_screen == "MAIN":
                        for btn_key, rect in self.hud.main_menu_rects.items():
                            if rect.collidepoint(pos):
                                if btn_key == "singleplayer":
                                    self.two_player_mode = False
                                    self.title_screen = "SETUP"
                                elif btn_key == "multiplayer":
                                    self.two_player_mode = True
                                    self.title_screen = "SETUP"
                                elif btn_key == "load" and self.saver.exists():
                                    self.load_saved_game()
                                elif btn_key == "tutorial":
                                    self.show_tutorial_modal = True
                                elif btn_key == "settings":
                                    self.title_screen = "SETTINGS"
                                elif btn_key == "quit":
                                    self.running = False
                                break
                    elif self.title_screen == "SETTINGS":
                        for opt_key, rect in self.hud.settings_rects.items():
                            if rect.collidepoint(pos):
                                self._handle_settings_click(opt_key)
                                break
                    else:
                        for mode_key, rect in self.hud.mode_rects.items():
                            if rect.collidepoint(pos):
                                self.two_player_mode = (mode_key == "2p")
                        for cls_key, rect in self.hud.class_rects.items():
                            if rect.collidepoint(pos):
                                self.selected_class = cls_key
                        for cls_key, rect in self.hud.class_rects_p2.items():
                            if rect.collidepoint(pos):
                                self.selected_class_p2 = cls_key
                        for diff_key, rect in self.hud.difficulty_rects.items():
                            if rect.collidepoint(pos):
                                self.difficulty = diff_key
                        if self.hud.start_rect.width > 0 and self.hud.start_rect.collidepoint(pos):
                            self.start_new_game()
                        elif self.hud.setup_back_rect.width > 0 and self.hud.setup_back_rect.collidepoint(pos):
                            self.title_screen = "MAIN"
                elif self.state == "PLAYING":
                    if self.hud.tutorial_btn_rect.width > 0 and self.hud.tutorial_btn_rect.collidepoint(pos):
                        self.show_tutorial_modal = True
                elif self.state in ("PAUSED", "GAMEOVER"):
                    for action, rect in self.hud.modal_buttons.items():
                        if rect.collidepoint(pos):
                            if action == "resume":
                                self.state = "PLAYING"
                            elif action == "settings":
                                self.show_settings_modal = True
                            elif action == "save":
                                self._save_game()
                            elif action == "tutorial":
                                self.show_tutorial_modal = True
                            elif action == "restart":
                                self.start_new_game()
                            elif action == "title":
                                self.state = "TITLE"
                                self.title_screen = "MAIN"
                            elif action == "endless" and self.outcome == "victory":
                                self.endless_mode = True
                                self.state = "PLAYING"
                            break
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11 or (
                    event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and (event.mod & pygame.KMOD_ALT)
                ):
                    self.toggle_fullscreen()
                    continue
                if event.key == pygame.K_h:
                    self.show_tutorial_modal = not self.show_tutorial_modal
                    continue
                if self.show_tutorial_modal:
                    if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                        self.show_tutorial_modal = False
                    continue
                if self.show_settings_modal:
                    if event.key == pygame.K_ESCAPE:
                        self.show_settings_modal = False
                    elif event.key == pygame.K_m:
                        muted = self.sound.toggle_mute()
                        self._show_toast("音效已靜音" if muted else "音效已開啟")
                    continue
                if event.key == pygame.K_m:
                    muted = self.sound.toggle_mute()
                    self._show_toast("音效已靜音" if muted else "音效已開啟")
                if self.state == "TITLE":
                    if self.title_screen == "MAIN":
                        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            self.two_player_mode = False
                            self.title_screen = "SETUP"
                        elif event.key == pygame.K_l and self.saver.exists():
                            self.load_saved_game()
                    elif self.title_screen == "SETTINGS":
                        if event.key == pygame.K_ESCAPE:
                            self.title_screen = "MAIN"
                    else:
                        if pygame.K_1 <= event.key <= pygame.K_5:
                            self.selected_class = HERO_CLASS_ORDER[event.key - pygame.K_1]
                        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            self.start_new_game()
                        elif event.key == pygame.K_ESCAPE:
                            self.title_screen = "MAIN"
                elif self.state == "PLAYING":
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.state = "PAUSED"
                    elif event.key == pygame.K_TAB:
                        self.tutorial_dismissed = not self.tutorial_dismissed
                    elif event.key == pygame.K_F5:
                        self._save_game()
                    elif event.key in (pygame.K_q, pygame.K_e):
                        self.use_class_skill(self.player)
                    elif event.key in (pygame.K_SPACE, pygame.K_LSHIFT) or (not self.two_player_mode and event.key == pygame.K_RSHIFT):
                        keys = pygame.key.get_pressed()
                        if self.two_player_mode:
                            dx = float(keys[pygame.K_d] - keys[pygame.K_a])
                            dy = float(keys[pygame.K_s] - keys[pygame.K_w])
                        else:
                            dx = float((keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]))
                            dy = float((keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP]))
                        if self.player.try_dash(dx, dy):
                            self.tutorial_used_dash = True
                            self.sound.play("dash")
                    elif self.two_player_mode and self.player2 is not None and event.key in (pygame.K_SLASH, pygame.K_RCTRL, pygame.K_KP0):
                        self.use_class_skill(self.player2)
                    elif self.two_player_mode and self.player2 is not None and event.key in (pygame.K_RSHIFT, pygame.K_RETURN, pygame.K_KP_ENTER):
                        keys = pygame.key.get_pressed()
                        dx2 = float(keys[pygame.K_RIGHT] - keys[pygame.K_LEFT])
                        dy2 = float(keys[pygame.K_DOWN] - keys[pygame.K_UP])
                        if self.player2.try_dash(dx2, dy2):
                            self.tutorial_used_dash = True
                            self.sound.play("dash")
                elif self.state == "PAUSED":
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        self.state = "PLAYING"
                    elif event.key == pygame.K_F5:
                        self._save_game()
                    elif event.key == pygame.K_r:
                        self.start_new_game()
                    elif event.key == pygame.K_t:
                        self.state = "TITLE"
                        self.title_screen = "MAIN"
                elif self.state == "GAMEOVER":
                    if event.key == pygame.K_c and self.outcome == "victory":
                        self.endless_mode = True
                        self.state = "PLAYING"
                    elif event.key == pygame.K_r:
                        self.start_new_game()
                    elif event.key == pygame.K_t:
                        self.state = "TITLE"
                        self.title_screen = "MAIN"

    def _update_physics(self, dt: float) -> None:
        self.elapsed += dt
        if self.toast_timer > 0.0:
            self.toast_timer -= dt
            if self.toast_timer <= 0.0:
                self.toast_text = None

        if self.state != "PLAYING" or self.show_tutorial_modal:
            return

        if self.raid_alert_timer > 0.0:
            self.raid_alert_timer = max(0.0, self.raid_alert_timer - dt)
        if self.furnace_under_attack_timer > 0.0:
            self.furnace_under_attack_timer = max(0.0, self.furnace_under_attack_timer - dt)
        if self.skill_vfxs:
            for v in self.skill_vfxs:
                v["timer"] = float(v["timer"]) - dt
            self.skill_vfxs = [v for v in self.skill_vfxs if float(v["timer"]) > 0.0]

        entered_night, entered_dawn = self.day_cycle.step(dt)
        if entered_night:
            self._spawn_night_raiders()
        elif entered_dawn:
            alive_raiders = sum(1 for a in self.animals if a.is_raider and a.alive)
            if alive_raiders > 0:
                self._show_toast(f"黎明破曉！仍有 {alive_raiders} 名夜間敵軍持續進攻，請將其殲滅！")
            else:
                bonus = 180 * max(1, self.day_cycle.night_wave)
                self.score += bonus
                self._show_toast(f"黎明破曉 — 第 {self.day_cycle.night_wave} 夜防線守住 (+{bonus} 分)")
            self.chests = [c for c in self.chests if not c.opened]

        is_day = self.day_cycle.phase == "DAY"
        self.camp.repair_structures(dt, is_day)

        keys = pygame.key.get_pressed()
        if self.two_player_mode and self.player2 is not None:
            dx1 = float(keys[pygame.K_d] - keys[pygame.K_a])
            dy1 = float(keys[pygame.K_s] - keys[pygame.K_w])
            dx2 = float(keys[pygame.K_RIGHT] - keys[pygame.K_LEFT])
            dy2 = float(keys[pygame.K_DOWN] - keys[pygame.K_UP])
            self.player.update(dt, dx1, dy1, self.world_map)
            self.player2.update(dt, dx2, dy2, self.world_map)
            # Rectangular soft screen leash so P1 and P2 enjoy full widescreen horizontal room while staying visible
            max_dx, max_dy = self._get_2p_leash_bounds()
            if not self.player.is_downed and not self.player2.is_downed:
                sdx = self.player2.x - self.player.x
                sdy = self.player2.y - self.player.y
                pulled = False
                if abs(sdx) > max_dx:
                    excess_x = (abs(sdx) - max_dx) * 0.5
                    sign_x = 1.0 if sdx > 0.0 else -1.0
                    self.player.x += sign_x * excess_x
                    self.player2.x -= sign_x * excess_x
                    pulled = True
                if abs(sdy) > max_dy:
                    excess_y = (abs(sdy) - max_dy) * 0.5
                    sign_y = 1.0 if sdy > 0.0 else -1.0
                    self.player.y += sign_y * excess_y
                    self.player2.y -= sign_y * excess_y
                    pulled = True
                if pulled:
                    self.player.x, self.player.y = self.world_map.clamp_position(self.player.x, self.player.y, self.player.radius)
                    self.player2.x, self.player2.y = self.world_map.clamp_position(self.player2.x, self.player2.y, self.player2.radius)
        else:
            dx = float((keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT]))
            dy = float((keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP]))
            self.player.update(dt, dx, dy, self.world_map)

        active_players = self._active_players()

        # Proportional Camp Sanctuary HP healing (12% max_hp/sec) for all active players
        for pl in active_players:
            if not pl.is_downed and pl.hp > 0.0 and math.hypot(pl.x - self.camp.x, pl.y - self.camp.y) <= self.camp.courtyard_radius * 0.85:
                pl.heal(get_camp_heal_per_sec(pl.max_hp) * dt)

        max_r = self.world_map.get_unlocked_max_radius()
        all_companions = [*self.mercenaries, *self.lumberjacks]

        # Ambient furnace embers
        if random.random() < dt * 7.0:
            self.particles.emit_ember(self.camp.x, self.camp.y - 6.0)

        # Auto attack for each alive player (respects unlocked ring for non-raider targets; supports melee AoE cleave)
        for pl in active_players:
            if pl.is_downed or pl.attack_timer > 0.0:
                continue
            cfg = pl.class_config
            best = None
            best_d = pl.attack_range
            for target in (*self.animals, *self.trees):
                if not target.alive:
                    continue
                if not getattr(target, "is_raider", False) and math.hypot(target.x - CAMP_CENTER_X, target.y - CAMP_CENTER_Y) > max_r:
                    continue
                d = math.hypot(target.x - pl.x, target.y - pl.y)
                if d <= best_d + target.radius:
                    best_d = d
                    best = target
            if best is not None:
                pl.attack_timer = pl.attack_cooldown
                pl.swing_visual_timer = 0.14
                ang = math.atan2(best.y - pl.y, best.x - pl.x)
                pl.facing_angle = ang
                pl.aim_lock_timer = 0.25
                if cfg.is_ranged:
                    kind = "mage_bolt" if pl.hero_class == "mage" else "player_arrow"
                    self.projectiles.append(
                        Projectile(
                            pl.x,
                            pl.y,
                            ang,
                            520.0 if pl.hero_class == "archer" else 420.0,
                            pl.attack_damage,
                            kind,
                            0.85,
                            cfg.aoe_radius,
                            False,
                        )
                    )
                    self.sound.play("magic" if pl.hero_class == "mage" else "arrow")
                else:
                    self.sound.play("chop" if isinstance(best, TreeNode) else "hit")
                    if cfg.aoe_radius > 0.0:
                        for sub in (*self.animals, *self.trees):
                            if not sub.alive:
                                continue
                            if not getattr(sub, "is_raider", False) and math.hypot(sub.x - CAMP_CENTER_X, sub.y - CAMP_CENTER_Y) > max_r:
                                continue
                            if sub is best or math.hypot(sub.x - best.x, sub.y - best.y) <= cfg.aoe_radius + sub.radius:
                                killed = sub.take_damage(pl.attack_damage, pl.x, pl.y, from_player=True)
                                burst_col = (196, 140, 82) if isinstance(sub, TreeNode) else (252, 165, 165)
                                self.particles.emit_burst(sub.x, sub.y, burst_col, count=4, speed=95.0, radius=3.0)
                                if killed:
                                    self._handle_defeated(sub, True)
                    else:
                        killed = best.take_damage(pl.attack_damage, pl.x, pl.y, from_player=True)
                        burst_col = (196, 140, 82) if isinstance(best, TreeNode) else (252, 165, 165)
                        self.particles.emit_burst(best.x, best.y, burst_col, count=5, speed=105.0, radius=3.0)
                        if killed:
                            self._handle_defeated(best, True)

        # Projectiles
        for p in self.projectiles:
            p.update(dt)
            if not p.alive:
                continue
            if p.kind in ("boss_thorn", "boss_frost"):
                hit_any = False
                for pl in active_players:
                    if not pl.is_downed and math.hypot(p.x - pl.x, p.y - pl.y) <= pl.radius + 7.0:
                        p.alive = False
                        hit_any = True
                        if pl.take_damage(p.damage, p.x, p.y):
                            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
                            self.sound.play("hurt")
                            if p.kind == "boss_frost":
                                pl.slow_timer = max(pl.slow_timer, 2.5)
                                self.particles.add_text(pl.x, pl.y - 24, "寒霜緩速!", (125, 211, 252))
                        break
                if not hit_any:
                    for comp in all_companions:
                        if not comp.is_recovering and math.hypot(p.x - comp.x, p.y - comp.y) <= comp.radius + 7.0:
                            p.alive = False
                            comp.take_damage(p.damage)
                            break
                continue
            from_player = p.kind in ("player_arrow", "mage_bolt", "merc_arrow", "merc_mage")
            by_player = p.kind in ("player_arrow", "mage_bolt")
            for target in (*self.animals, *self.trees):
                if not target.alive or id(target) in p.hit_ids:
                    continue
                t_dist = math.hypot(target.x - CAMP_CENTER_X, target.y - CAMP_CENTER_Y)
                if p.max_allowed_radius is not None and t_dist > p.max_allowed_radius:
                    continue
                if by_player and not getattr(target, "is_raider", False) and t_dist > max_r:
                    continue
                if math.hypot(p.x - target.x, p.y - target.y) <= target.radius + 8.0:
                    p.hit_ids.add(id(target))
                    if p.aoe_radius > 0.0:
                        self.particles.emit_burst(p.x, p.y, (192, 132, 252), count=8, speed=140.0, radius=3.5)
                        for sub in (*self.animals, *self.trees):
                            if not sub.alive:
                                continue
                            s_dist = math.hypot(sub.x - CAMP_CENTER_X, sub.y - CAMP_CENTER_Y)
                            if p.max_allowed_radius is not None and s_dist > p.max_allowed_radius:
                                continue
                            if by_player and not getattr(sub, "is_raider", False) and s_dist > max_r:
                                continue
                            if math.hypot(sub.x - p.x, sub.y - p.y) <= p.aoe_radius + sub.radius:
                                if sub.take_damage(p.damage, p.x, p.y, from_player=from_player):
                                    self._handle_defeated(sub, by_player, kill_kind=p.kind)
                        p.alive = False
                        break
                    else:
                        burst_col = (196, 140, 82) if isinstance(target, TreeNode) else (252, 165, 165)
                        self.particles.emit_burst(p.x, p.y, burst_col, count=4, speed=90.0, radius=3.0)
                        if target.take_damage(p.damage, p.x, p.y, from_player=from_player):
                            self._handle_defeated(target, by_player, kill_kind=p.kind)
                        if not p.pierce:
                            p.alive = False
                            break
        self.projectiles = [p for p in self.projectiles if p.alive]

        # Towers
        t_stats = get_tower_stats(self.camp.tower_level)
        for t in self.camp.towers:
            if not t.alive:
                continue
            t.cooldown_timer = max(0.0, t.cooldown_timer - dt)
            if t.cooldown_timer <= 0.0:
                target = next(
                    (
                        a
                        for a in self.animals
                        if a.alive
                        and a.species != "deer"
                        and math.hypot(a.x - CAMP_CENTER_X, a.y - CAMP_CENTER_Y) <= max_r
                        and math.hypot(a.x - t.x, a.y - t.y) <= t_stats["range"]
                    ),
                    None,
                )
                if target is not None:
                    t.cooldown_timer = float(t_stats["cooldown"])
                    ang = math.atan2(target.y - t.y, target.x - t.x)
                    self.projectiles.append(Projectile(t.x, t.y, ang, 540.0, float(t_stats["damage"]), "tower_arrow", 0.8, max_allowed_radius=max_r))
                    self.sound.play("tower")

        # Mercenaries & Lumberjacks (combat/chop/loot strictly inside max_r)
        follow_pl = (
            self.player
            if not self.player.is_downed
            else (self.player2 if self.player2 is not None and not self.player2.is_downed else self.player)
        )
        for m in self.mercenaries:
            msg = m.update(
                dt,
                follow_pl,
                self.camp,
                self.animals,
                self.projectiles,
                self.drops,
                max_r,
                on_enemy_defeated=lambda e: self._handle_defeated(e, False),
            )
            if msg:
                self._show_toast(msg)

        for lj in self.lumberjacks:
            msg = lj.update(
                dt,
                self.day_cycle.phase == "NIGHT",
                self.camp,
                max_r,
                self.trees,
                self.drops,
                lambda t: self._handle_defeated(t, False),
            )
            if msg:
                self._show_toast(msg)

        # Trees & Ground Drops
        for tree in self.trees:
            tree.tick_respawn(dt)

        # Wild Equipment Chests (only interactable inside unlocked rings; either player can open!)
        for chest in self.chests:
            if chest.opened:
                continue
            if math.hypot(chest.x - CAMP_CENTER_X, chest.y - CAMP_CENTER_Y) > max_r:
                continue
            opener = self._nearest_living_player(chest.x, chest.y)
            if opener is None:
                continue
            if chest.update_opening(dt, opener):
                equip = roll_chest_equipment(chest.ring, rarity=chest.rarity)
                opener.apply_equipment(equip)
                self.sound.play("upgrade")
                col = equip["color"]
                self.particles.emit_burst(chest.x, chest.y, col, count=16, speed=155.0, radius=4.0)
                self.particles.add_text(chest.x, chest.y - 26, f"P{opener.player_id} {equip['name']} ({equip['desc']})", col)
                self.score += int(equip.get("score", 100))
                self._show_toast(f"P{opener.player_id} 開啟寶箱！獲得【{equip['name']}】{equip['desc']}")

        for drop in self.drops:
            if drop.collected or drop.expired:
                continue
            # Snap to nearest non-downed player with room in backpack
            collector = self._nearest_living_player(
                drop.x,
                drop.y,
                predicate=lambda pl: not pl.is_backpack_full,
            )
            if collector is not None:
                drop.update(dt, collector.x, collector.y, True)
                if drop.collected and collector.add_to_backpack(drop.resource_type):
                    self.sound.play("pickup")
            else:
                drop.update(dt, self.player.x, self.player.y, False)
        self.drops = [d for d in self.drops if not d.collected and not d.expired]

        # Animals & Raiders AI (nearest-unit priority; supports 2P + Delta/Omega boss skills)
        spawned_summons: List[AnimalEntity] = []
        for a in self.animals:
            # Pick nearest living non-invisible player as AI target
            target_pl = self._nearest_living_player(
                a.x,
                a.y,
                predicate=lambda pl: not pl.is_invisible,
                default=self.player,
            )
            target_invis = target_pl.is_invisible or target_pl.is_downed
            slam, hit_dmg, hit_target = a.update_ai(
                dt,
                target_pl.x,
                target_pl.y,
                target_invis,
                self.animals,
                self.camp.x,
                self.camp.y,
                self.camp.walls,
                self.camp.towers,
                all_companions,
                self.camp.courtyard_radius,
                max_unlocked_radius=max_r,
            )
            if a.killed_by_confusion:
                for victim in a.killed_by_confusion:
                    self._handle_defeated(victim, False)
            if a.pending_thorns:
                thorn_dmg = float(round(a.contact_damage * 0.72))
                for ang in a.pending_thorns:
                    self.projectiles.append(Projectile(a.x, a.y, ang, 310.0, thorn_dmg, "boss_thorn", 1.35))
            if a.pending_frost_bolts:
                frost_dmg = float(round(a.contact_damage * 0.78))
                for ang in a.pending_frost_bolts:
                    self.projectiles.append(Projectile(a.x, a.y, ang, 365.0, frost_dmg, "boss_frost", 1.35))
                self.sound.play("magic")
            if a.pending_frost_nova:
                self.sound.play("slam")
                nx_f, ny_f = a.pending_frost_nova_pos if a.pending_frost_nova_pos is not None else (a.x, a.y)
                nova_dmg = float(round(a.contact_damage * 1.0))
                self.particles.emit_burst(nx_f, ny_f, (125, 211, 252), count=18, speed=180.0, radius=4.0)
                for pl in active_players:
                    if not pl.is_downed and math.hypot(pl.x - nx_f, pl.y - ny_f) <= a.frost_nova_radius:
                        if pl.take_damage(nova_dmg, nx_f, ny_f):
                            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
                            self.sound.play("hurt")
                            pl.slow_timer = max(pl.slow_timer, 2.5)
                            self.particles.add_text(pl.x, pl.y - 26, "寒霜新星緩速!", (125, 211, 252))
                for comp in all_companions:
                    if not comp.is_recovering and math.hypot(comp.x - nx_f, comp.y - ny_f) <= a.frost_nova_radius:
                        comp.take_damage(nova_dmg)
            if a.pending_root_snare is not None:
                rx, ry = a.pending_root_snare
                self.sound.play("slam")
                root_dmg = float(round(a.contact_damage * 0.95))
                self.particles.emit_burst(rx, ry, (192, 132, 252), count=16, speed=140.0, radius=4.0)
                for pl in active_players:
                    if not pl.is_downed and math.hypot(pl.x - rx, pl.y - ry) <= 68.0:
                        if pl.take_damage(root_dmg, rx, ry):
                            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
                            self.sound.play("hurt")
                            pl.root_timer = max(pl.root_timer, 1.6)
                            self.particles.add_text(pl.x, pl.y - 28, "根須纏繞! (衝刺解脫)", (232, 121, 249))
                for comp in all_companions:
                    if not comp.is_recovering and math.hypot(comp.x - rx, comp.y - ry) <= 68.0:
                        comp.take_damage(root_dmg)
            if a.pending_summons > 0:
                self.sound.play("howl")
                self._show_toast("[警戒] Omega 蝕林古樹王召喚腐化獸群！")
                diff_mult = DIFFICULTY_LEVELS.get(self.difficulty, DIFFICULTY_LEVELS["normal"]).raider_mult
                summon_max_r = min(WORLD_RADIUS - 36.0, max_r - 24.0 if not a.is_raider else WORLD_RADIUS - 36.0)
                summon_min_r = 45.0 if a.is_raider else self.camp.courtyard_radius + 52.0
                for s_idx in range(a.pending_summons):
                    ang = (s_idx / a.pending_summons) * math.tau + random.uniform(-0.3, 0.3)
                    sx_m = a.x + math.cos(ang) * 76.0
                    sy_m = a.y + math.sin(ang) * 76.0
                    s_dx = sx_m - CAMP_CENTER_X
                    s_dy = sy_m - CAMP_CENTER_Y
                    s_dist = math.hypot(s_dx, s_dy)
                    if s_dist > summon_max_r and s_dist > 0.0:
                        sx_m = CAMP_CENTER_X + (s_dx / s_dist) * summon_max_r
                        sy_m = CAMP_CENTER_Y + (s_dy / s_dist) * summon_max_r
                    elif s_dist < summon_min_r and s_dist > 0.0:
                        sx_m = CAMP_CENTER_X + (s_dx / s_dist) * summon_min_r
                        sy_m = CAMP_CENTER_Y + (s_dy / s_dist) * summon_min_r
                    spawned_summons.append(
                        AnimalEntity(
                            sx_m,
                            sy_m,
                            "wolf",
                            20.0,
                            WORLD_RADIUS - 30.0,
                            True,
                            round(1.4 * diff_mult, 4),
                            1.15,
                            damage_mult=round(1.2 * diff_mult, 4),
                        )
                    )
                self.particles.emit_burst(a.x, a.y, (192, 132, 252), count=20, speed=165.0, radius=4.5)
            if slam:
                self.sound.play("slam")
                slam_dmg = float(round(a.contact_damage * 1.25))
                for pl in active_players:
                    if not pl.is_downed and math.hypot(pl.x - a.x, pl.y - a.y) <= a.slam_radius:
                        if pl.take_damage(slam_dmg, a.x, a.y):
                            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
                            self.sound.play("hurt")
                for comp in all_companions:
                    if not comp.is_recovering and math.hypot(comp.x - a.x, comp.y - a.y) <= a.slam_radius:
                        comp.take_damage(slam_dmg)
                for w in self.camp.walls:
                    if w.alive and math.hypot(w.x - a.x, w.y - a.y) <= a.slam_radius + 22.0:
                        w.take_damage(float(round(slam_dmg * 0.75)))
                        self.furnace_under_attack_timer = max(self.furnace_under_attack_timer, 3.0)
                if math.hypot(self.camp.x - a.x, self.camp.y - a.y) <= a.slam_radius + 30.0:
                    self.furnace_under_attack_timer = 3.5
                    if self.camp.damage_furnace(float(round(slam_dmg * 0.65))):
                        self.state = "GAMEOVER"
                        self.outcome = "defeat"
                        self.defeat_reason = "furnace"
                        return
            if hit_dmg > 0.0 and hit_target is not None:
                if hit_target == "FURNACE":
                    self.furnace_under_attack_timer = 3.5
                    if self.camp.damage_furnace(hit_dmg):
                        self.state = "GAMEOVER"
                        self.outcome = "defeat"
                        self.defeat_reason = "furnace"
                        return
                else:
                    if hit_target in self.camp.walls or hit_target in self.camp.towers:
                        self.furnace_under_attack_timer = max(self.furnace_under_attack_timer, 3.0)
                    hit_target.take_damage(hit_dmg)
            if (
                a.alive
                and a.contact_damage > 0.0
                and a.stunned_timer <= 0.0
                and a.confused_timer <= 0.0
            ):
                for pl in active_players:
                    if not pl.is_downed and math.hypot(pl.x - a.x, pl.y - a.y) <= pl.radius + a.radius + 4.0:
                        if pl.take_damage(a.contact_damage, a.x, a.y):
                            pl.x, pl.y = self.world_map.clamp_position(pl.x, pl.y, pl.radius)
                            self.particles.emit_burst(pl.x, pl.y, (239, 68, 68), count=6, speed=110.0, radius=3.0)
                            self.sound.play("hurt")

        if spawned_summons:
            self.animals.extend(spawned_summons)
        self.animals = [a for a in self.animals if a.alive or not a.is_raider]

        # Player Death / 2P Downed & Revival Handling
        if self.two_player_mode and self.player2 is not None:
            for pl, mate in ((self.player, self.player2), (self.player2, self.player)):
                if not pl.is_downed and pl.hp <= 0.0:
                    pl.is_downed = True
                    pl.revive_progress = 0.0
                    pl.downed_auto_timer = 12.0
                    pl.dash_timer = 0.0
                    pl.root_timer = 0.0
                    pl.slow_timer = 0.0
                    self._show_toast(f"P{pl.player_id} 倒地！隊友靠近即可救援（或 12s 後復活）")
                elif pl.is_downed:
                    pl.downed_auto_timer -= dt
                    if not mate.is_downed and math.hypot(mate.x - pl.x, mate.y - pl.y) <= 68.0:
                        pl.revive_progress += dt / 1.8
                        if pl.revive_progress >= 1.0:
                            pl.is_downed = False
                            pl.revive_progress = 0.0
                            pl.hp = pl.max_hp * 0.65
                            pl.ghost_hp = pl.hp
                            pl.invuln_timer = 1.5
                            self.particles.emit_burst(pl.x, pl.y, (74, 222, 128), count=14, speed=130.0, radius=3.5)
                            self._show_toast(f"P{mate.player_id} 成功救起 P{pl.player_id}！")
                    else:
                        pl.revive_progress = max(0.0, pl.revive_progress - dt * 0.5)
                    if pl.downed_auto_timer <= 0.0 and pl.is_downed:
                        pl.is_downed = False
                        pl.revive_progress = 0.0
                        max_dx, max_dy = self._get_2p_leash_bounds()
                        camp_x = self.camp.x + (55.0 if pl.player_id == 1 else -55.0)
                        camp_y = self.camp.y + 30.0
                        if not mate.is_downed and (abs(mate.x - camp_x) > max_dx or abs(mate.y - camp_y) > max_dy):
                            rx_rev, ry_rev = self.world_map.clamp_position(
                                mate.x + (36.0 if pl.player_id == 1 else -36.0),
                                mate.y,
                                pl.radius,
                            )
                            pl.x, pl.y = rx_rev, ry_rev
                            self._show_toast(f"P{pl.player_id} 已於隊友身旁復活！")
                        else:
                            pl.x, pl.y = camp_x, camp_y
                            self._show_toast(f"P{pl.player_id} 已於營地復活！")
                        pl.hp = pl.max_hp * 0.55
                        pl.ghost_hp = pl.hp
                        pl.invuln_timer = 2.0
            if self.player.is_downed and self.player2.is_downed:
                self.state = "GAMEOVER"
                self.outcome = "defeat"
                self.defeat_reason = "player"
                return
        elif self.player.hp <= 0.0:
            self.state = "GAMEOVER"
            self.outcome = "defeat"
            self.defeat_reason = "player"
            return

        # Camp Batch Unloading, 8 Upgrades & Companion Hiring Pads (supports P1 & P2)
        for pl in active_players:
            if pl.is_downed:
                continue
            unloaded = self.camp.update_unloading(dt, pl)
            if unloaded:
                self.sound.play("unload")
                w_cnt, m_cnt = unloaded
                self.score += (w_cnt + m_cnt) * 10

        for pad in self.camp.pads:
            stepper = self._nearest_living_player(pad.x, pad.y)
            if stepper is None:
                continue
            up = pad.update(dt, stepper, self.camp)
            if up is not None:
                self._sync_p2_upgrades()
                self.sound.play("upgrade")
                self.particles.emit_burst(pad.x, pad.y, C_GOLD, count=14, speed=150.0, radius=4.0)
                key, new_lvl, label = up
                self.particles.add_text(pad.x, pad.y - 28, f"{pad.zh_title} Lv.{new_lvl}!", C_GOLD)
                self._show_toast(f"{pad.zh_title} 升至 Lv.{new_lvl} ({label})")
                if key == "furnace":
                    for zone in self.world_map.sync_unlocks(new_lvl):
                        self._show_toast(f"解鎖新地帶：{zone}！")
                    if self.camp.is_victory and not self.endless_mode:
                        self.state = "GAMEOVER"
                        self.outcome = "victory"
                        return

        excluded_merc_classes = tuple(pl.hero_class for pl in active_players)
        for mp in self.camp.merc_pads:
            stepper = self._nearest_living_player(mp.x, mp.y)
            if stepper is None:
                continue
            hired_cls = mp.update(
                dt,
                stepper,
                self.camp,
                self.day_cycle.night_wave,
                excluded_classes=excluded_merc_classes,
            )
            if hired_cls:
                self.sound.play("upgrade")
                self.mercenaries.append(MercenaryCompanion(hired_cls, len(self.mercenaries), self.camp.x, self.camp.y))
                self._show_toast(f"已招募傭兵：{HERO_CLASSES[hired_cls].zh_name}！")

        lj_stepper = self._nearest_living_player(self.camp.lumberjack_pad.x, self.camp.lumberjack_pad.y)
        if lj_stepper is not None and self.camp.lumberjack_pad.update(dt, lj_stepper, self.camp):
            self.sound.play("upgrade")
            self.lumberjacks.append(LumberjackWorker(len(self.lumberjacks), self.camp.x, self.camp.y))
            self._show_toast(f"已招募伐木工 ({self.camp.hired_lumberjacks}/{get_max_lumberjacks(self.camp.level)})！")

        self._update_tutorial_progress()
        self.particles.update(dt)
        self._update_vision_sources()

        view_w, view_h = self.screen.get_size()
        cam_targets = [pl for pl in active_players if not pl.is_downed] or active_players
        fx = sum(pl.x for pl in cam_targets) / len(cam_targets)
        fy = sum(pl.y for pl in cam_targets) / len(cam_targets)
        target_cx = max(0.0, min(float(max(0, WORLD_WIDTH - view_w)), fx - view_w * 0.5))
        target_cy = max(0.0, min(float(max(0, WORLD_HEIGHT - view_h)), fy - view_h * 0.5))
        self.cam_x += (target_cx - self.cam_x) * min(1.0, 9.0 * dt)
        self.cam_y += (target_cy - self.cam_y) * min(1.0, 9.0 * dt)

    def _render(self) -> None:
        view_w, view_h = self.screen.get_size()
        self.world_map.draw(self.screen, self.cam_x, self.cam_y, view_w, view_h)
        excluded_merc_classes = tuple(pl.hero_class for pl in self._active_players())
        self.camp.draw(
            self.screen,
            self.hud.world_font,
            self.hud.world_small_font,
            self.player,
            self.day_cycle.night_wave,
            self.cam_x,
            self.cam_y,
            self.elapsed,
            excluded_classes=excluded_merc_classes,
        )

        vx0 = self.cam_x - 70.0
        vy0 = self.cam_y - 70.0
        vx1 = self.cam_x + view_w + 70.0
        vy1 = self.cam_y + view_h + 70.0

        for t in self.trees:
            if not (vx0 <= t.x <= vx1 and vy0 <= t.y <= vy1):
                continue
            if self.state != "PLAYING" or self.fog.is_point_explored(t.x, t.y):
                t.draw(self.screen, self.cam_x, self.cam_y, self.elapsed)
        for c in self.chests:
            if not (vx0 <= c.x <= vx1 and vy0 <= c.y <= vy1):
                continue
            if self.state != "PLAYING" or self.fog.is_point_explored(c.x, c.y):
                c.draw(self.screen, self.cam_x, self.cam_y, self.elapsed)
        for d in self.drops:
            if not (vx0 <= d.x <= vx1 and vy0 <= d.y <= vy1):
                continue
            if self.state != "PLAYING" or self.fog.is_point_visible(d.x, d.y):
                d.draw(self.screen, self.cam_x, self.cam_y)
        for a in self.animals:
            margin_a = 260.0 if a.is_boss else 70.0
            in_view = (
                self.cam_x - margin_a <= a.x <= self.cam_x + view_w + margin_a
                and self.cam_y - margin_a <= a.y <= self.cam_y + view_h + margin_a
            )
            has_root_in_view = (
                a.root_windup > 0.0
                and vx0 <= a.root_target_x <= vx1
                and vy0 <= a.root_target_y <= vy1
            )
            if not (in_view or has_root_in_view):
                continue
            if self.state != "PLAYING" or has_root_in_view or self.fog.is_point_visible(a.x, a.y):
                a.draw(self.screen, self.cam_x, self.cam_y)
        for lj in self.lumberjacks:
            if self.state != "PLAYING" or lj.state == "SHELTERED" or lj.is_recovering or self.fog.is_point_visible(lj.x, lj.y):
                lj.draw(self.screen, self.hud.world_small_font, self.cam_x, self.cam_y)
        for m in self.mercenaries:
            if self.state != "PLAYING" or m.is_recovering or self.fog.is_point_visible(m.x, m.y):
                m.draw(self.screen, self.hud.world_small_font, self.cam_x, self.cam_y)

        self._draw_skill_range_and_vfx()
        self.player.draw(self.screen, self.cam_x, self.cam_y)
        if self.player2 is not None:
            self.player2.draw(self.screen, self.cam_x, self.cam_y)
            # Crisp P1 / P2 identification tags in 2P co-op mode
            for pl, tag_col in ((self.player, (134, 239, 172)), (self.player2, (125, 211, 252))):
                if pl.is_downed:
                    rev_s = max(0, int(math.ceil(pl.downed_auto_timer)))
                    lbl_t = f"P{pl.player_id} (倒地 {rev_s}s)"
                    col_t = (252, 165, 165)
                else:
                    lbl_t = f"P{pl.player_id}"
                    col_t = tag_col
                t_s, _ = self.hud._get_cached_text(self.hud.world_small_font, lbl_t, col_t)
                self.screen.blit(t_s, (int(pl.x - self.cam_x) - t_s.get_width() // 2, int(pl.y - self.cam_y) - 42))
        for p in self.projectiles:
            p.draw(self.screen, self.cam_x, self.cam_y)
        self.particles.draw(self.screen, self.hud.world_small_font, self.cam_x, self.cam_y)

        mouse_pos = pygame.mouse.get_pos() if hasattr(pygame, "mouse") else (0, 0)
        if self.state == "PLAYING":
            self.fog.draw_overlay(self.screen, self.cam_x, self.cam_y, view_w, view_h)
            warm_lights = [(self.camp.x, self.camp.y, max(165.0, self.camp.courtyard_radius * 0.62))]
            self.world_map.draw_night_overlay(
                self.screen,
                self.day_cycle.darkness_alpha,
                self.fog.live_circles,
                self.cam_x,
                self.cam_y,
                phase=self.day_cycle.phase,
                dusk_warmth=self.day_cycle.dusk_warmth,
                elapsed=self.elapsed,
                warm_lights=warm_lights,
            )
            active_players = self._active_players()
            boss = next(
                (
                    a
                    for a in self.animals
                    if a.alive and a.is_boss and any(math.hypot(a.x - pl.x, a.y - pl.y) <= 720.0 for pl in active_players)
                ),
                None,
            )
            focus_pl = (
                self.player
                if not self.player.is_downed
                else (self.player2 if self.player2 is not None and not self.player2.is_downed else self.player)
            )
            self.hud.draw(
                self.screen,
                self.player,
                self.camp,
                self.day_cycle,
                self.world_map.get_zone_name(focus_pl.x, focus_pl.y),
                boss,
                self.score,
                self.bosses_slain,
                self.fog,
                self.trees,
                self.animals,
                self.toast_text,
                mercenaries=self.mercenaries,
                lumberjacks=self.lumberjacks,
                muted=self.sound.muted,
                elapsed=self.elapsed,
                difficulty=self.difficulty,
                tutorial_info=self._get_tutorial_info(),
                mouse_pos=mouse_pos,
                cam_x=self.cam_x,
                cam_y=self.cam_y,
                raid_alert_timer=self.raid_alert_timer,
                furnace_under_attack_timer=self.furnace_under_attack_timer,
                chests=self.chests,
                player2=self.player2,
            )
        elif self.state == "TITLE":
            self.hud.draw_title_overlay(
                self.screen,
                self.selected_class,
                self.saver.exists(),
                mouse_pos=mouse_pos,
                selected_difficulty=self.difficulty,
                two_player_mode=self.two_player_mode,
                selected_class_p2=self.selected_class_p2,
                title_screen=self.title_screen,
                muted=self.sound.muted,
                is_fullscreen=self.is_fullscreen,
                show_skill_preview=self.show_skill_preview,
                elapsed=self.elapsed,
            )
        else:
            self.hud.draw_pause_or_gameover(
                self.screen,
                self.state,
                self.outcome,
                self.defeat_reason,
                self.player,
                self.camp,
                max(self.best_wave, self.day_cycle.night_wave),
                self.score,
                self.bosses_slain,
                mouse_pos=mouse_pos,
                difficulty=self.difficulty,
                player2=self.player2,
                toast_text=self.toast_text,
            )
        if self.show_settings_modal:
            self.hud.draw_settings_overlay(
                self.screen,
                muted=self.sound.muted,
                is_fullscreen=self.is_fullscreen,
                difficulty=self.difficulty,
                show_skill_preview=self.show_skill_preview,
                mouse_pos=mouse_pos,
                in_game=True,
            )
        if self.show_tutorial_modal:
            self.hud.draw_tutorial_modal(self.screen, self.difficulty, mouse_pos=mouse_pos)
        pygame.display.flip()

    def _draw_skill_range_and_vfx(self) -> None:
        """Render optional smooth skill range preview (when enabled in Settings) plus active AoE shockwaves."""
        if self.state != "PLAYING":
            return

        # 1. Optional subtle preview ring/cone (disabled by default for clean Minecraft visuals; smoothed via preview_angle)
        if getattr(self, "show_skill_preview", False):
            for pl in self._active_players():
                if pl.is_downed or not pl.can_use_skill():
                    continue
                px = int(pl.x - self.cam_x)
                py = int(pl.y - self.cam_y)
                cls = pl.hero_class
                cfg = pl.class_config
                if cls == "archer":
                    fan_r = 380
                    ang_c = getattr(pl, "preview_angle", pl.facing_angle)
                    a0 = ang_c - 1.1
                    a1 = ang_c + 1.1
                    p_start = (int(px + math.cos(a0) * fan_r), int(py + math.sin(a0) * fan_r))
                    p_end = (int(px + math.cos(a1) * fan_r), int(py + math.sin(a1) * fan_r))
                    pygame.draw.line(self.screen, cfg.color, (px, py), p_start, 2)
                    pygame.draw.line(self.screen, cfg.color, (px, py), p_end, 2)
                    prev_pt = p_start
                    for i in range(1, 15):
                        ang = a0 + (i / 14.0) * (a1 - a0)
                        cur_pt = (int(px + math.cos(ang) * fan_r), int(py + math.sin(ang) * fan_r))
                        pygame.draw.line(self.screen, cfg.color, prev_pt, cur_pt, 2)
                        prev_pt = cur_pt
                else:
                    rad_map = {"mage": 300, "warrior": 235, "assassin": 84, "tank": 390}
                    rad = rad_map.get(cls, 200)
                    cache_key = (cls, rad)
                    fill_surf = self._skill_preview_cache.get(cache_key)
                    if fill_surf is None:
                        fill_surf = pygame.Surface((rad * 2 + 4, rad * 2 + 4), pygame.SRCALPHA)
                        pygame.draw.circle(fill_surf, (cfg.color[0], cfg.color[1], cfg.color[2], 18), (rad + 2, rad + 2), rad)
                        self._skill_preview_cache[cache_key] = fill_surf
                    self.screen.blit(fill_surf, (px - rad - 2, py - rad - 2))
                    segs = max(20, int((math.tau * rad) / 42.0))
                    rot = self.elapsed * 0.28
                    for i in range(segs):
                        ang0 = rot + (i / segs) * math.tau
                        ang1 = rot + ((i + 0.5) / segs) * math.tau
                        p0 = (int(px + math.cos(ang0) * rad), int(py + math.sin(ang0) * rad))
                        p1 = (int(px + math.cos(ang1) * rad), int(py + math.sin(ang1) * rad))
                        pygame.draw.line(self.screen, cfg.color, p0, p1, 2)

        # 2. Active cast shockwaves / filled AoE visuals (supports simultaneous P1 & P2 casts)
        for v in self.skill_vfxs:
            progress = 1.0 - max(0.0, float(v["timer"]) / max(0.01, float(v["max_timer"])))
            alpha_fill = int(95 * (1.0 - progress))
            alpha_ring = int(235 * (1.0 - progress))
            col = v["color"]
            vx = int(float(v["x"]) - self.cam_x)
            vy = int(float(v["y"]) - self.cam_y)
            max_rad = int(float(v["radius"]))
            cur_rad = max(12, int(max_rad * (0.28 + 0.72 * progress)))

            if v["kind"] == "archer":
                size = max_rad * 2 + 6
                surf = self._get_skill_vfx_surface(size, size)
                cx, cy = max_rad + 3, max_rad + 3
                a0 = float(v["angle"]) - 1.1
                a1 = float(v["angle"]) + 1.1
                pts = [(cx, cy)]
                for i in range(15):
                    ang = a0 + (i / 14.0) * (a1 - a0)
                    pts.append((int(cx + math.cos(ang) * cur_rad), int(cy + math.sin(ang) * cur_rad)))
                pygame.draw.polygon(surf, (col[0], col[1], col[2], alpha_fill), pts)
                pygame.draw.polygon(surf, (col[0], col[1], col[2], alpha_ring), pts, 3)
                self.screen.blit(surf, (vx - cx, vy - cy))
            else:
                size = max_rad * 2 + 8
                surf = self._get_skill_vfx_surface(size, size)
                cx, cy = max_rad + 4, max_rad + 4
                pygame.draw.circle(surf, (col[0], col[1], col[2], alpha_fill), (cx, cy), cur_rad)
                pygame.draw.circle(surf, (col[0], col[1], col[2], alpha_ring), (cx, cy), cur_rad, 4)
                pygame.draw.circle(surf, (col[0], col[1], col[2], max(0, alpha_ring // 2)), (cx, cy), max_rad, 2)
                self.screen.blit(surf, (vx - cx, vy - cy))

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            self._process_events()
            self._update_physics(dt)
            self._render()
        pygame.quit()
