"""Comprehensive unit tests for Forest Adventure Python OOP modules (headless)."""

import os
import sys
import tempfile
import types
import unittest

if "pygame" not in sys.modules:
    pygame_stub = types.ModuleType("pygame")
    pygame_stub.error = RuntimeError
    pygame_stub.SRCALPHA = 0
    pygame_stub.BLEND_RGBA_MIN = 1
    pygame_stub.BLEND_RGBA_MAX = 2

    def _make_surf(*a, **kw):
        sz = a[0] if a else (1280, 720)
        return types.SimpleNamespace(
            fill=lambda *x, **y: None,
            blit=lambda *x, **y: None,
            copy=lambda: _make_surf(sz),
            set_alpha=lambda *x: None,
            subsurface=lambda *x: _make_surf((64, 64)),
            get_size=lambda: sz,
        )

    pygame_stub.Surface = _make_surf
    pygame_stub.font = types.SimpleNamespace(
        Font=object,
        SysFont=lambda *a, **kw: types.SimpleNamespace(
            render=lambda *x, **y: types.SimpleNamespace(get_width=lambda: 40, get_height=lambda: 14, set_alpha=lambda *z: None),
            metrics=lambda ch: [(0, 10, 0, 10, 10)],
        ),
        match_font=lambda *a, **kw: None,
    )
    pygame_stub.Rect = lambda x, y, w, h: types.SimpleNamespace(
        x=x,
        y=y,
        width=w,
        height=h,
        right=x + w,
        bottom=y + h,
        centerx=x + w // 2,
        collidepoint=lambda pt: x <= pt[0] <= x + w and y <= pt[1] <= y + h,
    )
    pygame_stub.image = types.SimpleNamespace(load=lambda *a, **kw: types.SimpleNamespace())
    pygame_stub.transform = types.SimpleNamespace(smoothscale=lambda s, sz: _make_surf(sz))
    pygame_stub.draw = types.SimpleNamespace(
        circle=lambda *a, **kw: None,
        rect=lambda *a, **kw: None,
        ellipse=lambda *a, **kw: None,
        line=lambda *a, **kw: None,
        lines=lambda *a, **kw: None,
        polygon=lambda *a, **kw: None,
        arc=lambda *a, **kw: None,
    )
    pygame_stub.mixer = types.SimpleNamespace(
        get_init=lambda: False,
        init=lambda **kw: None,
        Sound=lambda **kw: None,
    )
    sys.modules["pygame"] = pygame_stub

from python_game.camp import Camp
from python_game.companion import LumberjackWorker, MercenaryCompanion
from python_game.defense import Projectile
from python_game.fog import FogOfWar
from python_game.player import Player
from python_game.resource import AnimalEntity, DroppedItem, EquipmentChest, TreeNode
from python_game.save_manager import SaveManager
from python_game.settings import (
    CAMP_CENTER_X,
    CAMP_CENTER_Y,
    CHEST_RARITIES,
    DROPPED_ITEM_LIFETIME,
    HERO_CLASS_ORDER,
    MAX_UPGRADE_LEVEL,
    RING_BANDS,
    UPGRADE_TABLES,
    WILD_EQUIPMENT_POOL,
    WORLD_RADIUS,
    can_upgrade_facility,
    get_camp_courtyard_radius,
    get_camp_heal_per_sec,
    get_max_lumberjacks,
    get_tower_stats,
    get_unload_config,
    get_unlocked_mercenary_slots,
    night_wave_scaling,
    roll_chest_equipment,
)
from python_game.world_map import WorldMap


class TestForestAdventureOOP(unittest.TestCase):
    def test_circular_8_ring_clamping_and_unlocks(self) -> None:
        self.assertEqual(len(RING_BANDS), 10)
        world = WorldMap()
        cx, _ = world.clamp_position(CAMP_CENTER_X + 1200.0, CAMP_CENTER_Y, 20.0)
        self.assertLessEqual(abs(cx - CAMP_CENTER_X), 580.1)

        unlocked = world.sync_unlocks(10)
        self.assertGreater(len(unlocked), 0)
        ex, _ = world.clamp_position(CAMP_CENTER_X + 3500.0, CAMP_CENTER_Y, 20.0)
        self.assertLessEqual(abs(ex - CAMP_CENTER_X), WORLD_RADIUS - 19.9)

    def test_5_hero_classes_skills_and_assassin_cd_cut(self) -> None:
        self.assertEqual(len(HERO_CLASS_ORDER), 5)
        assassin = Player("assassin")
        tank = Player("tank")
        self.assertGreater(tank.max_hp, assassin.max_hp)
        self.assertGreater(assassin.attack_damage, tank.attack_damage)

        assassin.skill_cooldown_left = 10.0
        assassin.on_enemy_killed()
        self.assertEqual(assassin.skill_cooldown_left, 5.0)

        self.assertTrue(assassin.try_dash(1.0, 0.0))
        self.assertTrue(assassin.is_dashing)
        self.assertFalse(assassin.take_damage(40.0, assassin.x + 20.0, assassin.y))

    def test_8_facilities_furnace_gate_and_courtyard_expansion(self) -> None:
        camp = Camp()
        self.assertEqual(len(camp.pads), 8)
        self.assertNotIn("campSize", [p.key for p in camp.pads])
        self.assertTrue(can_upgrade_facility("furnace", 1, 1))
        self.assertFalse(can_upgrade_facility("wall", 1, 1))
        self.assertTrue(can_upgrade_facility("wall", 1, 2))

        player = Player("warrior", x=camp.x, y=camp.y)
        camp.wood = 200
        camp.meat = 200

        # Trying to upgrade Wall before Furnace is blocked
        wall_pad = next(p for p in camp.pads if p.key == "wall")
        player.x, player.y = wall_pad.x, wall_pad.y
        for _ in range(10):
            wall_pad.update(0.1, player, camp)
        self.assertEqual(camp.wall_level, 1)

        # Upgrade Furnace to Lv.2 -> courtyard expands & unlocks Wall/Tower upgrades
        base_r = camp.courtyard_radius
        furnace_pad = next(p for p in camp.pads if p.key == "furnace")
        player.x, player.y = furnace_pad.x, furnace_pad.y
        for _ in range(10):
            furnace_pad.update(0.1, player, camp)
        self.assertEqual(camp.level, 2)
        self.assertGreater(camp.courtyard_radius, base_r)
        self.assertEqual(camp.courtyard_radius, get_camp_courtyard_radius(2))

        player.x, player.y = wall_pad.x, wall_pad.y
        for _ in range(10):
            wall_pad.update(0.1, player, camp)
        self.assertEqual(camp.wall_level, 2)
        self.assertEqual(len(camp.walls), 12)

        tower_pad = next(p for p in camp.pads if p.key == "tower")
        player.x, player.y = tower_pad.x, tower_pad.y
        for _ in range(10):
            tower_pad.update(0.1, player, camp)
        self.assertEqual(camp.tower_level, 2)
        self.assertEqual(len(camp.towers), 2)

        self.assertFalse(camp.damage_furnace(100.0))
        self.assertTrue(camp.damage_furnace(camp.furnace_hp + 10.0))

    def test_unload_efficiency_and_proportional_camp_heal(self) -> None:
        i1, b1 = get_unload_config(1)
        i8, b8 = get_unload_config(8)
        self.assertLess(i8, i1)
        self.assertGreater(b8, b1)

        camp = Camp()
        player = Player("tank", x=camp.x, y=camp.y)
        player.backpack_level = 8
        player.backpack_items = ["wood"] * 12
        res = camp.update_unloading(0.05, player)
        self.assertIsNotNone(res)
        self.assertEqual(res[0], b8)
        self.assertEqual(camp.wood, b8)

        warrior = Player("warrior")
        tank = Player("tank")
        self.assertGreater(get_camp_heal_per_sec(tank.max_hp), get_camp_heal_per_sec(warrior.max_hp))

    def test_3_boss_tiers_and_6s_out_of_combat_regen(self) -> None:
        boar = AnimalEntity(3000, 2200, "boar")
        wolf = AnimalEntity(3100, 2200, "wolf")
        bear = AnimalEntity(3200, 2200, "bear")
        self.assertEqual((boar.max_hp, boar.contact_damage), (115, 34.0))
        self.assertEqual((wolf.max_hp, wolf.contact_damage), (135, 40.0))
        self.assertEqual((bear.max_hp, bear.contact_damage), (290, 56.0))

        alpha = AnimalEntity(3400, 2200, "alpha_boss")
        beta = AnimalEntity(3600, 2200, "beta_boss")
        gamma = AnimalEntity(3800, 2200, "gamma_boss")
        self.assertEqual(alpha.boss_tier, 1)
        self.assertEqual(beta.boss_tier, 2)
        self.assertEqual(gamma.boss_tier, 3)
        self.assertEqual((alpha.max_hp, alpha.contact_damage), (960, 72.0))
        self.assertEqual((beta.max_hp, beta.contact_damage), (1800, 92.0))
        self.assertEqual((gamma.max_hp, gamma.contact_damage), (3100, 108.0))
        self.assertAlmostEqual(alpha.mode_timer, 1.25)
        self.assertAlmostEqual(beta.mode_timer, 1.05)
        self.assertAlmostEqual(gamma.mode_timer, 0.88)

        alpha.take_damage(300.0, from_player=True)
        hp_after_hit = alpha.hp
        alpha.time_since_player_hit = 6.2
        alpha.update_ai(0.5, player_x=2200.0, player_y=2200.0)
        self.assertGreater(alpha.hp, hp_after_hit)

        w9 = night_wave_scaling(9, MAX_UPGRADE_LEVEL)
        self.assertEqual(w9["boss_tier"], "gamma_boss")
        self.assertEqual(w9["boss_count"], 1)

    def test_fog_unlocked_boundary_and_companion_recovery(self) -> None:
        fog = FogOfWar()
        self.assertTrue(fog.is_point_explored(CAMP_CENTER_X, CAMP_CENTER_Y))
        # Helper vision clipped at max_r = 600 cannot reveal point at r=640
        fog.update_vision_sources([(CAMP_CENTER_X + 570.0, CAMP_CENTER_Y, 200.0, 600.0)])
        self.assertFalse(fog.is_point_visible(CAMP_CENTER_X + 640.0, CAMP_CENTER_Y))
        self.assertTrue(fog.is_point_visible(CAMP_CENTER_X + 585.0, CAMP_CENTER_Y))

        self.assertEqual(get_unlocked_mercenary_slots(2), 2)
        merc = MercenaryCompanion("mage", 0, CAMP_CENTER_X, CAMP_CENTER_Y)
        camp = Camp()
        player = Player("warrior", x=CAMP_CENTER_X, y=CAMP_CENTER_Y)

        # Enemy outside unlocked radius (r=750 > 600) is ignored by merc
        far_wolf = AnimalEntity(CAMP_CENTER_X + 750.0, CAMP_CENTER_Y, "wolf", 605.0, 850.0)
        projs: list[Projectile] = []
        merc.x, merc.y = CAMP_CENTER_X + 550.0, CAMP_CENTER_Y
        merc.update(0.1, player, camp, [far_wolf], projs, [], 600.0)
        self.assertEqual(len(projs), 0)

        # Projectile clamped at max_allowed_radius
        p = Projectile(CAMP_CENTER_X + 590.0, CAMP_CENTER_Y, 0.0, 300.0, 20.0, "merc_arrow", 1.0, max_allowed_radius=600.0)
        p.update(0.2)
        self.assertFalse(p.alive)

        # Merc takes lethal damage -> RECOVERING -> retreats to Camp & revives
        merc.take_damage(999.0)
        self.assertTrue(merc.is_recovering)
        self.assertEqual(merc.status_mode, "RECOVERING")
        merc.x, merc.y = camp.x, camp.y
        for _ in range(60):
            merc.update(0.1, player, camp, [], projs, [], 600.0)
        self.assertFalse(merc.is_recovering)
        self.assertEqual(merc.hp, merc.max_hp)

    def test_nearest_unit_aggro_and_lumberjack_cap_and_drops(self) -> None:
        self.assertEqual(get_tower_stats(2)["damage"], 9.0)
        self.assertEqual(get_tower_stats(8)["damage"], 36.0)
        self.assertEqual(UPGRADE_TABLES["backpack"][0][3], 16)
        self.assertEqual(UPGRADE_TABLES["backpack"][7][3], 135)

        t1 = TreeNode(2400.0, 2200.0, 1, False)
        t4_gold = TreeNode(2600.0, 2200.0, 4, True)
        self.assertEqual(t1.drop_count, 3)
        self.assertEqual(t4_gold.drop_count, 10)

        drop = DroppedItem(2350.0, 2200.0, "wood")
        self.assertEqual(DROPPED_ITEM_LIFETIME, 30.0)
        for _ in range(300):
            drop.update(0.1, 3000.0, 3000.0, True)
        self.assertTrue(drop.expired)

        camp = Camp()
        camp.level = 5
        self.assertEqual(get_max_lumberjacks(1), 1)
        self.assertEqual(get_max_lumberjacks(5), 5)

        # Enemy prioritizes closer active lumberjack over further player
        worker = LumberjackWorker(0, camp.x, camp.y)
        worker.x, worker.y = CAMP_CENTER_X + 500.0, CAMP_CENTER_Y
        wolf = AnimalEntity(CAMP_CENTER_X + 515.0, CAMP_CENTER_Y, "wolf", 380.0, 1100.0)
        _, hit_dmg, hit_tgt = wolf.update_ai(
            0.1,
            player_x=CAMP_CENTER_X + 900.0,
            player_y=CAMP_CENTER_Y,
            camp_courtyard_radius=camp.courtyard_radius,
            companions=[worker],
        )
        self.assertGreater(hit_dmg, 0.0)
        self.assertIs(hit_tgt, worker)

        # Lumberjack full backpack deposits directly to Camp Hearth
        worker.x, worker.y = camp.x + 10.0, camp.y
        worker.backpack = ["wood"] * worker.capacity
        msg = worker.update(0.1, False, camp, 1360.0, [], [])
        self.assertIsNotNone(msg)
        self.assertEqual(camp.wood, worker.capacity)
        self.assertEqual(len(worker.backpack), 0)

    def test_save_and_load_v5(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = SaveManager(os.path.join(tmpdir, "save_v5.json"))
            player = Player("mage", x=2300.0, y=2200.0)
            player.weapon_level = 4
            camp = Camp()
            camp.wall_level = 3
            camp.level = 5
            self.assertTrue(mgr.save({"player": player.to_dict(), "camp": camp.to_dict(), "score": 900}))
            loaded = mgr.load()
            self.assertIsNotNone(loaded)
            p2 = Player()
            p2.load_dict(loaded["player"])
            c2 = Camp()
            c2.load_dict(loaded["camp"])
            self.assertEqual(p2.hero_class, "mage")
            self.assertEqual(p2.weapon_level, 4)
            self.assertEqual(c2.level, 5)
            self.assertEqual(c2.wall_level, 3)

    def test_render_paths_and_smooth_fog_and_cjk_font_fallback(self) -> None:
        from python_game.settings import load_ui_font

        surf = sys.modules["pygame"].Surface((1280, 720))
        font = load_ui_font(16, bold=True)
        self.assertIsNotNone(font)

        world = WorldMap()
        world.draw(surf, 1560.0, 1840.0, 1280, 720)
        fog = FogOfWar()
        fog.update_vision_sources([
            (CAMP_CENTER_X, CAMP_CENTER_Y, 425.0, None),
            (CAMP_CENTER_X + 100.0, CAMP_CENTER_Y, 350.0, None),
            (CAMP_CENTER_X + 540.0, CAMP_CENTER_Y, 170.0, 600.0),
        ])
        fog.draw_overlay(surf, 1560.0, 1840.0, 1280, 720)
        world.draw_night_overlay(surf, 0.45, fog.live_circles, 1560.0, 1840.0)

        camp = Camp()
        player = Player("warrior")
        camp.draw(surf, font, font, player, 1, 1560.0, 1840.0, 1.5)
        player.draw(surf, 1560.0, 1840.0)

        # Verify HUDRenderer draws Title, In-Game HUD, Pause, and GameOver cleanly
        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        hud = HUDRenderer()
        cycle = DayNightCycle()
        hud.draw_title_overlay(surf, "warrior", True, mouse_pos=(200, 220), selected_difficulty="easy")
        self.assertEqual(len(hud.difficulty_rects), 4)
        hud.draw(
            surf,
            player,
            camp,
            cycle,
            "第 1/8 環・營地聖所",
            None,
            120,
            0,
            fog,
            [],
            [],
            "測試訊息",
            [],
            [],
            True,
            1.0,
            difficulty="extreme",
            tutorial_info=(1, 6, "1. 採集資源", "用 WASD 靠近樹林自動砍樹"),
            mouse_pos=(200, 220),
        )
        hud.draw_tutorial_modal(surf, "normal", mouse_pos=(640, 500))
        hud.draw_pause_or_gameover(surf, "PAUSED", "none", "none", player, camp, 2, 120, 0, mouse_pos=(640, 500), difficulty="hard")
        self.assertIn("resume", hud.modal_buttons)
        self.assertIn("tutorial", hud.modal_buttons)
        hud.draw_pause_or_gameover(surf, "GAMEOVER", "victory", "none", player, camp, 5, 3200, 3, mouse_pos=(640, 500), difficulty="extreme")
        self.assertIn("endless", hud.modal_buttons)

    def test_four_difficulties_and_unlocked_ring_free_roaming(self) -> None:
        from python_game.settings import DIFFICULTY_LEVELS

        self.assertEqual(set(DIFFICULTY_LEVELS.keys()), {"easy", "normal", "hard", "extreme"})
        w1_easy = night_wave_scaling(1, 1, "easy")
        w1_norm = night_wave_scaling(1, 1, "normal")
        w1_hard = night_wave_scaling(1, 1, "hard")
        w1_extr = night_wave_scaling(1, 1, "extreme")

        self.assertAlmostEqual(w1_easy["hp_mult"], 0.5)
        self.assertAlmostEqual(w1_easy["damage_mult"], 0.5)
        self.assertAlmostEqual(w1_norm["hp_mult"], 0.75)
        self.assertAlmostEqual(w1_norm["damage_mult"], 0.75)
        self.assertAlmostEqual(w1_hard["hp_mult"], 1.0)
        self.assertAlmostEqual(w1_hard["damage_mult"], 1.0)
        self.assertAlmostEqual(w1_extr["hp_mult"], 1.5)
        self.assertAlmostEqual(w1_extr["damage_mult"], 1.5)

        raider_easy = AnimalEntity(3000, 2200, "wolf", 20.0, 2090.0, True, float(w1_easy["hp_mult"]), 1.0, damage_mult=float(w1_easy["damage_mult"]))
        raider_extr = AnimalEntity(3000, 2200, "wolf", 20.0, 2090.0, True, float(w1_extr["hp_mult"]), 1.0, damage_mult=float(w1_extr["damage_mult"]))
        self.assertEqual(raider_easy.max_hp, round(135 * 0.5))
        self.assertEqual(raider_easy.contact_damage, float(round(40 * 0.5)))
        self.assertEqual(raider_extr.max_hp, round(135 * 1.5))
        self.assertEqual(raider_extr.contact_damage, float(round(40 * 1.5)))

        # High-ring Wolf (Ring 5: min_ring_r=1105, home at r=1120)
        ring5_wolf = AnimalEntity(CAMP_CENTER_X + 1120.0, CAMP_CENTER_Y, "wolf", 1105.0, 1360.0)
        # While Ring 5 is still locked (max_unlocked_radius=600), wolf stays clamped >= 1105
        ring5_wolf.x = CAMP_CENTER_X + 1050.0
        ring5_wolf.update_ai(0.1, player_x=CAMP_CENTER_X + 950.0, player_y=CAMP_CENTER_Y, max_unlocked_radius=600.0)
        self.assertGreaterEqual(ring5_wolf.x - CAMP_CENTER_X, 1104.9)

        # Once Ring 5 is unlocked (max_unlocked_radius=1360), wolf can freely chase inward past 1105!
        ring5_wolf.x = CAMP_CENTER_X + 1110.0
        for _ in range(10):
            ring5_wolf.update_ai(0.1, player_x=CAMP_CENTER_X + 800.0, player_y=CAMP_CENTER_Y, camp_courtyard_radius=324.0, max_unlocked_radius=1360.0)
        self.assertLess(ring5_wolf.x - CAMP_CENTER_X, 1000.0)

    def test_bugfixes_unload_zone_and_melee_merc_kill_callback(self) -> None:
        camp = Camp()
        player = Player("warrior", x=camp.x + camp.unload_radius - 5.0, y=camp.y)
        player.backpack_items = ["wood", "meat"]
        # Unloading works everywhere inside visual unload_radius (previously broken beyond 78px)
        res = camp.update_unloading(0.1, player)
        self.assertIsNotNone(res)

        # Wall upgrade does not secretly full-heal damaged furnace
        camp.level = 2
        camp.furnace_hp = 200.0
        camp.wall_level = 2
        camp.rebuild_defenses(full_heal=True)
        self.assertAlmostEqual(camp.furnace_hp, 200.0)

        # Melee mercenary kill invokes on_enemy_defeated callback
        merc = MercenaryCompanion("warrior", 0, CAMP_CENTER_X + 420.0, CAMP_CENTER_Y)
        merc.x, merc.y = CAMP_CENTER_X + 420.0, CAMP_CENTER_Y
        wolf = AnimalEntity(CAMP_CENTER_X + 440.0, CAMP_CENTER_Y, "wolf", 380.0, 600.0)
        wolf.hp = 1.0
        defeated: list = []
        merc.update(0.1, player, camp, [wolf], [], [], 600.0, on_enemy_defeated=defeated.append)
        self.assertEqual(len(defeated), 1)
        self.assertIs(defeated[0], wolf)

    def test_wild_equipment_chest_opening_stats_and_save_load(self) -> None:
        import random

        self.assertEqual(set(CHEST_RARITIES.keys()), {"rare", "epic", "legendary"})
        self.assertEqual(len(WILD_EQUIPMENT_POOL), 5)

        # Higher ring increases epic/legendary probability
        rng_low = random.Random(101)
        rng_high = random.Random(101)
        low_high_tier = sum(1 for _ in range(300) if roll_chest_equipment(2, rng_low)["rarity"] in ("epic", "legendary"))
        high_high_tier = sum(1 for _ in range(300) if roll_chest_equipment(8, rng_high)["rarity"] in ("epic", "legendary"))
        self.assertGreater(high_high_tier, low_high_tier)

        # Chest proximity opening channel (<= 46px for 0.55s)
        chest = EquipmentChest(CAMP_CENTER_X + 450.0, CAMP_CENTER_Y, ring=2, rarity="epic")
        player = Player("mage", x=CAMP_CENTER_X + 520.0, y=CAMP_CENTER_Y)
        self.assertFalse(chest.update_opening(0.6, player))
        self.assertFalse(chest.opened)

        player.x = chest.x + 20.0
        self.assertFalse(chest.update_opening(0.3, player))
        self.assertGreater(chest.open_timer, 0.0)
        self.assertTrue(chest.update_opening(0.3, player))
        self.assertTrue(chest.opened)
        # Cannot open twice
        self.assertFalse(chest.update_opening(0.6, player))

        # Apply all 5 equipment stats & verify caps + heal-on-max_hp
        base_atk = player.attack_damage
        base_hp = player.max_hp
        base_spd = player.move_speed
        base_cd = player.get_effective_skill_cooldown()
        player.hp = 50.0

        player.apply_equipment({"name": "精良·狂狼利刃符", "rarity": "rare", "stat": "attack_pct", "value": 0.10, "desc": "攻擊 +10%"})
        player.apply_equipment({"name": "史詩·古樹生命核", "rarity": "epic", "stat": "max_hp", "value": 35.0, "desc": "血量上限 +35"})
        player.apply_equipment({"name": "精良·疾風羽翼環", "rarity": "rare", "stat": "speed_pct", "value": 0.10, "desc": "移速 +10%"})
        player.apply_equipment({"name": "傳說·秘銀磐石甲", "rarity": "legendary", "stat": "armor_pct", "value": 0.95, "desc": "減傷 +95%"})
        player.apply_equipment({"name": "傳說·星辰秘法漏", "rarity": "legendary", "stat": "cdr_pct", "value": 0.80, "desc": "冷卻縮減 +80%"})

        self.assertAlmostEqual(player.attack_damage, base_atk * 1.10, places=3)
        self.assertAlmostEqual(player.max_hp, base_hp + 35.0, places=3)
        self.assertAlmostEqual(player.hp, 85.0, places=3)
        self.assertAlmostEqual(player.move_speed, base_spd * 1.10, places=3)
        self.assertAlmostEqual(player.armor_reduction, 0.85, places=4)
        self.assertAlmostEqual(player.bonus_cdr_pct, 0.45, places=4)
        self.assertAlmostEqual(player.get_effective_skill_cooldown(), base_cd * 0.55, places=3)
        self.assertEqual(len(player.collected_equipment), 5)

        # Save & load round-trip preserves equipment bonuses & list
        saved_dict = player.to_dict()
        restored = Player()
        restored.load_dict(saved_dict)
        self.assertAlmostEqual(restored.bonus_attack_pct, player.bonus_attack_pct, places=4)
        self.assertAlmostEqual(restored.bonus_max_hp, player.bonus_max_hp, places=2)
        self.assertAlmostEqual(restored.bonus_speed_pct, player.bonus_speed_pct, places=4)
        self.assertAlmostEqual(restored.bonus_armor_pct, player.bonus_armor_pct, places=4)
        self.assertAlmostEqual(restored.bonus_cdr_pct, 0.45, places=4)
        self.assertEqual(len(restored.collected_equipment), 5)

        # Backward compatibility with legacy save lacking equipment keys
        legacy = Player()
        legacy.load_dict({"hero_class": "warrior", "x": 2200.0, "y": 2200.0, "hp": 100.0})
        self.assertEqual(legacy.bonus_attack_pct, 0.0)
        self.assertEqual(legacy.bonus_max_hp, 0.0)
        self.assertEqual(legacy.collected_equipment, [])

        # Headless draw checks for chest, aura cache, chest serialization, minimap rarities, and pause modal
        EquipmentChest._AURA_CACHE.clear()
        surf = sys.modules["pygame"].Surface((1280, 720))
        chest.draw(surf, 1560.0, 1840.0, 1.2)
        unopened_rare = EquipmentChest(CAMP_CENTER_X + 410.0, CAMP_CENTER_Y, ring=2, rarity="rare")
        unopened_epic = EquipmentChest(CAMP_CENTER_X + 425.0, CAMP_CENTER_Y, ring=3, rarity="epic")
        unopened_chest = EquipmentChest(CAMP_CENTER_X + 440.0, CAMP_CENTER_Y, ring=4, rarity="legendary")
        unopened_chest.open_timer = 0.25
        unopened_chest.draw(surf, 1560.0, 1840.0, 1.2)
        cached_count = len(EquipmentChest._AURA_CACHE)
        self.assertEqual(cached_count, 1)
        # Re-drawing with the same quantized radius reuses cached aura surface
        s1, _ = EquipmentChest._get_aura_surface("legendary", 22, CHEST_RARITIES["legendary"]["color"])
        s2, _ = EquipmentChest._get_aura_surface("legendary", 23, CHEST_RARITIES["legendary"]["color"])
        self.assertIs(s1, s2)
        self.assertLessEqual(len(EquipmentChest._AURA_CACHE), EquipmentChest._AURA_CACHE_MAX_SIZE)

        # Chest serialization round-trip preserves position, ring, rarity, and opened flag
        opened_rt = EquipmentChest.from_dict(chest.to_dict())
        unopened_rt = EquipmentChest.from_dict(unopened_chest.to_dict())
        self.assertTrue(opened_rt.opened)
        self.assertEqual(opened_rt.ring, 2)
        self.assertEqual(opened_rt.rarity, "epic")
        self.assertAlmostEqual(opened_rt.x, chest.x, places=1)
        self.assertFalse(unopened_rt.opened)
        self.assertEqual(unopened_rt.rarity, "legendary")

        # SaveManager round-trip with chests list & legacy save without chests
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = SaveManager(os.path.join(tmpdir, "save_chests.json"))
            self.assertTrue(mgr.save({"chests": [chest.to_dict(), unopened_chest.to_dict()]}))
            loaded = mgr.load()
            self.assertIsNotNone(loaded)
            restored_chests = [EquipmentChest.from_dict(c) for c in loaded["chests"]]
            self.assertEqual(len(restored_chests), 2)
            self.assertTrue(restored_chests[0].opened)
            self.assertFalse(restored_chests[1].opened)
            # Dawn empty-chest cleanup removes opened chests before respawn
            cleaned = [c for c in restored_chests if not c.opened]
            self.assertEqual(len(cleaned), 1)
            self.assertEqual(cleaned[0].rarity, "legendary")

        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        hud = HUDRenderer()
        camp = Camp()
        fog = FogOfWar()
        fog.update_vision_sources([(CAMP_CENTER_X + 425.0, CAMP_CENTER_Y, 200.0, None)])
        hud.draw(
            surf,
            restored,
            camp,
            DayNightCycle(),
            "第 2/8 環・晨光草坪",
            None,
            500,
            0,
            fog,
            [],
            [],
            None,
            chests=[unopened_rare, unopened_epic, unopened_chest, chest],
        )
        hud.draw_pause_or_gameover(surf, "PAUSED", "none", "none", restored, camp, 1, 500, 0)
        surf_1080 = sys.modules["pygame"].Surface((1920, 1080))
        hud.draw_pause_or_gameover(surf_1080, "PAUSED", "none", "none", restored, camp, 1, 500, 0)

    def test_mage_orb_hostile_kill_chest_drop(self) -> None:
        import random
        from python_game.settings import (
            MAGE_ORB_BOSS_CHEST_DROP_CHANCE,
            MAGE_ORB_CHEST_DROP_CHANCE,
            MAGE_ORB_PROJECTILE_KINDS,
            should_drop_orb_chest,
        )

        self.assertIn("mage_bolt", MAGE_ORB_PROJECTILE_KINDS)
        self.assertIn("merc_mage", MAGE_ORB_PROJECTILE_KINDS)
        self.assertNotIn("player_arrow", MAGE_ORB_PROJECTILE_KINDS)
        self.assertGreater(MAGE_ORB_BOSS_CHEST_DROP_CHANCE, MAGE_ORB_CHEST_DROP_CHANCE)

        rng = random.Random(2026)
        normal_drops = sum(1 for _ in range(1000) if should_drop_orb_chest(False, rng))
        boss_drops = sum(1 for _ in range(1000) if should_drop_orb_chest(True, rng))
        self.assertGreater(normal_drops, 180)
        self.assertLess(normal_drops, 320)
        self.assertGreater(boss_drops, 680)
        self.assertLess(boss_drops, 820)

    def test_10_rings_delta_omega_bosses_and_2p_coop(self) -> None:
        self.assertEqual(MAX_UPGRADE_LEVEL, 10)
        self.assertEqual(len(RING_BANDS), 10)
        for key, table in UPGRADE_TABLES.items():
            self.assertEqual(len(table), 10, f"{key} should have 10 levels")

        w12 = night_wave_scaling(12, 10, "hard")
        w15 = night_wave_scaling(15, 10, "hard")
        self.assertEqual(w12["boss_tier"], "delta_boss")
        self.assertEqual(w15["boss_tier"], "omega_boss")

        delta = AnimalEntity(CAMP_CENTER_X + 2200.0, CAMP_CENTER_Y, "delta_boss", 2125.0, 2365.0)
        omega = AnimalEntity(CAMP_CENTER_X + 2450.0, CAMP_CENTER_Y, "omega_boss", 2375.0, 2590.0)
        self.assertTrue(delta.is_boss)
        self.assertTrue(omega.is_boss)
        self.assertEqual(delta.boss_tier, 4)
        self.assertEqual(omega.boss_tier, 5)

        # Omega summons 3 wolves at 70% HP
        omega.hp = omega.max_hp * 0.65
        omega.update_ai(0.1, player_x=CAMP_CENTER_X + 2400.0, player_y=CAMP_CENTER_Y, max_unlocked_radius=2620.0)
        self.assertEqual(omega.pending_summons, 3)

        # Player slow debuff reduces speed; dash breaks Root Snare
        p1 = Player("warrior", player_id=1)
        p2 = Player("mage", player_id=2)
        base_spd = p1.move_speed
        p1.slow_timer = 2.0
        self.assertAlmostEqual(p1.move_speed, base_spd * 0.60, places=2)
        p1.root_timer = 1.6
        self.assertTrue(p1.try_dash(1.0, 0.0))
        self.assertEqual(p1.root_timer, 0.0)

        # 2P Title & In-Game HUD + Delta/Omega Boss draw smoke test
        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        surf = sys.modules["pygame"].Surface((1280, 720))
        hud = HUDRenderer()
        hud.draw_title_overlay(surf, "warrior", True, two_player_mode=True, selected_class_p2="mage")
        self.assertEqual(len(hud.mode_rects), 2)
        self.assertEqual(len(hud.class_rects_p2), 5)
        delta.draw(surf, 1560.0, 1840.0)
        omega.draw(surf, 1560.0, 1840.0)
        hud.draw(
            surf,
            p1,
            Camp(),
            DayNightCycle(),
            "第 10/10 環・蝕林禁核",
            omega,
            5000,
            5,
            FogOfWar(),
            [],
            [delta, omega],
            None,
            player2=p2,
        )

    def test_regression_fog_migration_boss_edges_and_2p_coop_fixes(self) -> None:
        import math
        import random
        from python_game.fog import FOG_CELL_SIZE, FOG_GRID_DIM
        from python_game.settings import get_dash_cost_for_boost, roll_chest_rarity
        from python_game.ui_hud import HUDRenderer

        # 1. Legacy 4400x4400 (55x55) fog migration remaps cleanly onto 5400x5400 (68x68)
        self.assertEqual(FOG_GRID_DIM, math.ceil(5400 / FOG_CELL_SIZE))
        fog = FogOfWar()
        # Pick an outer cell at (2200 + 1200, 2200) in legacy 55x55 grid -> should land at (2700 + 1200, 2700)
        old_c = int((2200.0 + 1200.0) // FOG_CELL_SIZE)
        old_r = int(2200.0 // FOG_CELL_SIZE)
        old_idx = old_r * 55 + old_c
        fog.import_explored_indices([-5, 999999, old_idx], source_grid_dim=55, source_center=(2200.0, 2200.0))
        self.assertTrue(fog.is_point_explored(CAMP_CENTER_X + 1200.0, CAMP_CENTER_Y))

        # 2. Ring 9/10 EquipmentChest preservation & Lv.9/Lv.10 formula scaling
        ch10 = EquipmentChest(CAMP_CENTER_X + 2450.0, CAMP_CENTER_Y, ring=10, rarity="legendary")
        rt10 = EquipmentChest.from_dict(ch10.to_dict())
        self.assertEqual(rt10.ring, 10)
        self.assertEqual(rt10.rarity, "legendary")
        rng8 = random.Random(77)
        rng10 = random.Random(77)
        leg8 = sum(1 for _ in range(400) if roll_chest_rarity(8, rng8) == "legendary")
        leg10 = sum(1 for _ in range(400) if roll_chest_rarity(10, rng10) == "legendary")
        self.assertGreater(leg10, leg8)
        self.assertLess(get_dash_cost_for_boost(10), get_dash_cost_for_boost(9))
        self.assertLess(get_tower_stats(10)["cooldown"], get_tower_stats(9)["cooldown"])

        # 3. Delta Frost Nova records PRE-backstep position & Boss respawn clears all windups/summon flags
        delta = AnimalEntity(CAMP_CENTER_X + 2250.0, CAMP_CENTER_Y, "delta_boss", 2125.0, 2365.0)
        pre_x, pre_y = delta.x, delta.y
        delta.frost_nova_windup = 0.05
        delta.update_ai(0.1, player_x=pre_x - 100.0, player_y=pre_y, max_unlocked_radius=2620.0)
        self.assertTrue(delta.pending_frost_nova)
        self.assertIsNotNone(delta.pending_frost_nova_pos)
        self.assertAlmostEqual(delta.pending_frost_nova_pos[0], pre_x, places=1)
        self.assertGreater(delta.x, pre_x + 50.0)  # backstepped away from player

        omega = AnimalEntity(CAMP_CENTER_X + 2450.0, CAMP_CENTER_Y, "omega_boss", 2375.0, 2590.0)
        omega.root_windup = 0.4
        omega.slam_windup_timer = 0.3
        omega.summon_70_done = True
        omega.summon_35_done = True
        omega.stunned_timer = 1.5
        omega.take_damage(99999.0, from_player=True)
        self.assertFalse(omega.alive)
        omega.update_ai(41.0, player_x=CAMP_CENTER_X, player_y=CAMP_CENTER_Y)
        self.assertTrue(omega.alive)
        self.assertEqual(omega.root_windup, 0.0)
        self.assertEqual(omega.slam_windup_timer, 0.0)
        self.assertEqual(omega.stunned_timer, 0.0)
        self.assertFalse(omega.summon_70_done)
        self.assertFalse(omega.summon_35_done)

        # Omega slam releases 12 thorns
        omega.slam_windup_timer = 0.05
        slam_fired, _, _ = omega.update_ai(0.1, player_x=omega.x - 100.0, player_y=omega.y, max_unlocked_radius=2620.0)
        self.assertTrue(slam_fired)
        self.assertEqual(len(omega.pending_thorns), 12)

        # 4. 2P independent unloading timers (P2 outside camp must NOT wipe P1's unload timer!)
        camp = Camp()
        p1 = Player("warrior", x=camp.x + 20.0, y=camp.y, player_id=1)
        p2 = Player("mage", x=camp.x + 500.0, y=camp.y, player_id=2)
        p1.backpack_items = ["wood", "wood", "meat"]
        unloaded_any = False
        for _ in range(6):
            res1 = camp.update_unloading(0.02, p1)
            res2 = camp.update_unloading(0.02, p2)
            self.assertIsNone(res2)
            if res1 is not None:
                unloaded_any = True
        self.assertTrue(unloaded_any)
        self.assertGreater(camp.wood + camp.meat, 0)

        # 5. 2P MercPad excludes BOTH P1 and P2 classes regardless of who steps on the pad
        camp.wood = 200
        camp.meat = 200
        mp0 = camp.merc_pads[0]
        p2.x, p2.y = mp0.x, mp0.y
        hired = None
        for _ in range(10):
            res = mp0.update(0.1, p2, camp, night_wave=2, excluded_classes=(p1.hero_class, p2.hero_class))
            if res is not None:
                hired = res
                break
        self.assertIsNotNone(hired)
        self.assertNotIn(hired, (p1.hero_class, p2.hero_class))
        self.assertEqual(hired, "archer")

        # 6. 2P Player downed state round-trip & 2P Pause/GameOver HUD smoke test (720p & 1080p)
        p2.is_downed = True
        p2.hp = 0.0
        p2.downed_auto_timer = 7.5
        p2_restored = Player(player_id=2)
        p2_restored.load_dict(p2.to_dict())
        self.assertTrue(p2_restored.is_downed)
        self.assertEqual(p2_restored.hp, 0.0)
        self.assertAlmostEqual(p2_restored.downed_auto_timer, 7.5, places=1)

        p1.apply_equipment({"name": "傳說·秘銀磐石甲", "rarity": "legendary", "stat": "armor_pct", "value": 0.90, "desc": "減傷 +90%"})
        p2_restored.apply_equipment({"name": "史詩·星辰秘法漏", "rarity": "epic", "stat": "cdr_pct", "value": 0.50, "desc": "冷卻縮減 +50%"})
        hud = HUDRenderer()
        for sz in ((1280, 720), (1920, 1080)):
            srf = sys.modules["pygame"].Surface(sz)
            hud.draw_pause_or_gameover(srf, "PAUSED", "none", "none", p1, camp, 4, 1500, 2, difficulty="hard", player2=p2_restored)
            hud.draw_pause_or_gameover(srf, "GAMEOVER", "defeat", "player", p1, camp, 4, 1500, 2, difficulty="hard", player2=p2_restored)
            hud.draw_tutorial_modal(srf, "normal")
            camp.draw(srf, hud.world_font, hud.world_small_font, p1, 2, 2000.0, 2300.0, 1.0, excluded_classes=(p1.hero_class, p2_restored.hero_class))

    def test_game_level_2p_vfx_orb_drops_and_legacy_save_migration(self) -> None:
        from python_game.game import Game
        from python_game.particle import ParticleSystem
        from python_game.sound_manager import SoundManager
        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        # Build a lightweight headless Game instance without opening a real display window
        g = Game.__new__(Game)
        g.is_fullscreen = False
        g.windowed_size = (1280, 720)
        g.screen = sys.modules["pygame"].Surface((1280, 720))
        g.sound = SoundManager()
        g.hud = HUDRenderer()
        g.selected_class = "warrior"
        g.selected_class_p2 = "mage"
        g.two_player_mode = True
        g.difficulty = "normal"
        g.world_map = WorldMap()
        g.fog = FogOfWar()
        g.day_cycle = DayNightCycle()
        g.player = Player("warrior", player_id=1)
        g.player2 = Player("mage", player_id=2)
        g.camp = Camp()
        g.particles = ParticleSystem()
        g.trees = []
        g.animals = []
        g.chests = []
        g.drops = []
        g.projectiles = []
        g.mercenaries = []
        g.lumberjacks = []
        g.state = "PLAYING"
        g.outcome = "none"
        g.defeat_reason = "none"
        g.endless_mode = False
        g.elapsed = 1.0
        g.cam_x = float(CAMP_CENTER_X - 640)
        g.cam_y = float(CAMP_CENTER_Y - 360)
        g.score = 0
        g.best_wave = 0
        g.bosses_slain = 0
        g.toast_text = None
        g.toast_timer = 0.0
        g.raid_alert_timer = 0.0
        g.furnace_under_attack_timer = 0.0
        g.skill_vfxs = []
        g._skill_preview_cache = {}
        g.show_tutorial_modal = False
        g.tutorial_dismissed = False
        g.tutorial_step = 0
        g.tutorial_used_dash = False
        g.tutorial_used_skill = False

        # 1. Simultaneous P1 & P2 skill casts preserve BOTH VFXs and render cleanly
        g.use_class_skill(g.player)
        g.use_class_skill(g.player2)
        self.assertEqual(len(g.skill_vfxs), 2)
        self.assertEqual({v["kind"] for v in g.skill_vfxs}, {"warrior", "mage"})
        g._draw_skill_range_and_vfx()

        # 2. P2 gathering advances tutorial step 0 -> 1
        g.player2.add_to_backpack("wood")
        g._update_tutorial_progress()
        self.assertEqual(g.tutorial_step, 1)

        # 3. Mage orb kills never drop chests on deer or trees; Omega guarantees Epic/Legendary Ring 10 chest
        deer = AnimalEntity(CAMP_CENTER_X + 450.0, CAMP_CENTER_Y, "deer", 380.0, 600.0)
        tree = TreeNode(CAMP_CENTER_X + 460.0, CAMP_CENTER_Y, 1, False)
        g._handle_defeated(deer, True, kill_kind="mage_bolt")
        g._handle_defeated(tree, True, kill_kind="mage_bolt")
        self.assertEqual(len(g.chests), 0)

        omega = AnimalEntity(CAMP_CENTER_X + 2450.0, CAMP_CENTER_Y, "omega_boss", 2375.0, 2590.0)
        g._handle_defeated(omega, True, kill_kind="mage_bolt")
        self.assertEqual(len(g.chests), 1)
        self.assertEqual(g.chests[0].ring, 10)
        self.assertIn(g.chests[0].rarity, ("epic", "legendary"))

        # 4. Legacy 4400x4400 save file migrates player, chest, and fog coordinates cleanly to 5400x5400
        with tempfile.TemporaryDirectory() as tmpdir:
            g.saver = SaveManager(os.path.join(tmpdir, "legacy_save.json"))
            old_c = int(2200.0 // 80)
            old_r = int(2200.0 // 80)
            legacy_payload = {
                "player": {"hero_class": "warrior", "x": 2215.0, "y": 2180.0, "hp": 120.0},
                "camp": {"level": 8, "wall_level": 8, "tower_level": 8, "wood": 100, "meat": 50},
                "explored": [old_r * 55 + old_c],
                "difficulty": "normal",
                "chests": [{"x": 2600.0, "y": 2200.0, "ring": 2, "rarity": "epic", "opened": False}],
            }
            self.assertTrue(g.saver.save(legacy_payload))
            self.assertTrue(g.load_saved_game())
            # Player shifted by +500,+500 from legacy camp center (2200,2200) -> (2700,2700)
            self.assertAlmostEqual(g.player.x, 2715.0, places=1)
            self.assertAlmostEqual(g.player.y, 2680.0, places=1)
            self.assertEqual(len(g.chests), 1)
            self.assertAlmostEqual(g.chests[0].x, 3100.0, places=1)
            self.assertTrue(g.fog.is_point_explored(CAMP_CENTER_X, CAMP_CENTER_Y))

    def test_polisher_caches_nearest_player_and_narrow_hud_downed_countdown(self) -> None:
        from python_game.camp import UpgradePad
        from python_game.game import Game
        from python_game.particle import ParticleSystem
        from python_game.sound_manager import SoundManager
        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        # 1. UpgradePad dim icon cache reuses dimmed surface without per-frame copy
        UpgradePad._DIM_ICON_CACHE.clear()
        fake_icon = sys.modules["pygame"].Surface((52, 52))
        dim1 = UpgradePad._get_dim_icon("wall", fake_icon, 52)
        dim2 = UpgradePad._get_dim_icon("wall", fake_icon, 52)
        self.assertIs(dim1, dim2)
        self.assertEqual(len(UpgradePad._DIM_ICON_CACHE), 1)

        # 2. HUDRenderer unified _get_cached_text & narrow-window / downed countdown rendering
        hud = HUDRenderer()
        lbl1, sh1 = hud._get_cached_text(hud.font, "快取測試", (255, 255, 255))
        lbl2, sh2 = hud._get_cached_text(hud.font, "快取測試", (255, 255, 255))
        self.assertIs(lbl1, lbl2)
        self.assertIs(sh1, sh2)

        camp = Camp()
        fog = FogOfWar()
        cycle = DayNightCycle()
        p1 = Player("archer", player_id=1)
        p2 = Player("tank", player_id=2)
        p1.is_downed = True
        p1.hp = 0.0
        p1.downed_auto_timer = 8.4
        p2.is_downed = True
        p2.hp = 0.0
        p2.downed_auto_timer = 4.2
        for sz in ((960, 600), (1280, 720), (1920, 1080)):
            srf = sys.modules["pygame"].Surface(sz)
            hud.draw(
                srf, p1, camp, cycle, "第 10/10 環・蝕林禁核", None, 2500, 3,
                fog, [], [], "測試訊息", muted=True, elapsed=1.0,
                difficulty="extreme", player2=p2,
            )
            status_left = hud._draw_minecraft_bottom_hud(srf, p1, camp, cycle, 2500, 1.0, player2=p2)
            hint_x = hud._s(14)
            hint_gap = hud._s(10)
            hint_w = max(hud._s(120), min(hud._s(370), status_left - hint_x - hint_gap))
            self.assertLessEqual(hint_x + hint_w, status_left - hint_gap)

        # 3. Game._skill_vfx_cache reuse, _nearest_living_player, and 2P tutorial step 5
        g = Game.__new__(Game)
        g.screen = sys.modules["pygame"].Surface((1280, 720))
        g.sound = SoundManager()
        g.hud = hud
        g.two_player_mode = True
        g.player = Player("archer", x=CAMP_CENTER_X + 100.0, y=CAMP_CENTER_Y, player_id=1)
        g.player2 = Player("tank", x=CAMP_CENTER_X + 400.0, y=CAMP_CENTER_Y, player_id=2)
        g.camp = camp
        g.particles = ParticleSystem()
        g.animals = []
        g.projectiles = []
        g.state = "PLAYING"
        g.elapsed = 1.0
        g.cam_x = float(CAMP_CENTER_X - 640)
        g.cam_y = float(CAMP_CENTER_Y - 360)
        g.skill_vfxs = []
        g._skill_preview_cache = {}
        g._skill_vfx_cache = {}
        g.tutorial_dismissed = False
        g.tutorial_step = 4
        g.tutorial_used_skill = False

        # Nearest living player honors distance, downed state, predicate, and default
        self.assertIs(g._nearest_living_player(CAMP_CENTER_X + 380.0, CAMP_CENTER_Y), g.player2)
        g.player2.is_downed = True
        self.assertIs(g._nearest_living_player(CAMP_CENTER_X + 380.0, CAMP_CENTER_Y), g.player)
        g.player.is_downed = True
        self.assertIsNone(g._nearest_living_player(CAMP_CENTER_X, CAMP_CENTER_Y))
        self.assertIs(g._nearest_living_player(CAMP_CENTER_X, CAMP_CENTER_Y, default=g.player), g.player)

        # 2P tutorial step 5 mentions P2 keys
        t_info = g._get_tutorial_info()
        self.assertIsNotNone(t_info)
        self.assertIn("RShift", t_info[3])

        # Skill VFX cache reuses (846, 846) and (788, 788) scratch surfaces across draws
        g.player.is_downed = False
        g.player2.is_downed = False
        g.use_class_skill(g.player)
        g.use_class_skill(g.player2)
        g._draw_skill_range_and_vfx()
        first_surfs = dict(g._skill_vfx_cache)
        self.assertIn((846, 846), first_surfs)
        self.assertIn((788, 788), first_surfs)
        g._draw_skill_range_and_vfx()
        for k, s_obj in first_surfs.items():
            self.assertIs(g._skill_vfx_cache[k], s_obj)

    def test_minecraft_layered_menus_archer_smooth_aim_and_rect_2p_leash(self) -> None:
        import math
        from python_game.game import Game
        from python_game.particle import ParticleSystem
        from python_game.sound_manager import SoundManager
        from python_game.ui_hud import HUDRenderer
        from python_game.world_map import DayNightCycle

        hud = HUDRenderer()
        # 1. Layered Title Menus (MAIN / SETUP / SETTINGS) across 960x600, 1280x720, 1920x1080
        for sz in ((960, 600), (1280, 720), (1920, 1080)):
            srf = sys.modules["pygame"].Surface(sz)
            hud.draw_title_overlay(srf, "warrior", True, title_screen="MAIN", elapsed=1.2)
            self.assertEqual(
                set(hud.main_menu_rects.keys()),
                {"singleplayer", "multiplayer", "load", "tutorial", "settings", "quit"},
            )
            self.assertGreater(hud.load_rect.width, 0)
            hud.draw_title_overlay(srf, "warrior", False, title_screen="MAIN", elapsed=1.2)
            self.assertEqual(hud.load_rect.width, 0)

            hud.draw_title_overlay(srf, "archer", True, two_player_mode=True, selected_class_p2="mage", title_screen="SETUP")
            self.assertEqual(len(hud.class_rects), 5)
            self.assertEqual(len(hud.class_rects_p2), 5)
            self.assertEqual(len(hud.difficulty_rects), 4)
            self.assertGreater(hud.start_rect.width, 0)
            self.assertGreater(hud.setup_back_rect.width, 0)

            hud.draw_title_overlay(
                srf,
                "archer",
                True,
                title_screen="SETTINGS",
                muted=False,
                is_fullscreen=False,
                show_skill_preview=False,
            )
            self.assertEqual(
                set(hud.settings_rects.keys()),
                {"mute", "fullscreen", "difficulty", "skill_preview", "done"},
            )

        # Pause modal includes 2-tier button hierarchy with all 6 action keys preserved (1P & 2P)
        camp = Camp()
        p1 = Player("archer", player_id=1)
        p2 = Player("mage", player_id=2)
        for sz in ((960, 600), (1280, 720), (1920, 1080)):
            srf_m = sys.modules["pygame"].Surface(sz)
            for pl2 in (None, p2):
                hud.draw_pause_or_gameover(
                    srf_m, "PAUSED", "none", "none", p1, camp, 2, 800, 1, difficulty="normal", player2=pl2
                )
                self.assertEqual(
                    set(hud.modal_buttons.keys()),
                    {"resume", "save", "settings", "tutorial", "restart", "title"},
                )
                self.assertLess(hud.modal_buttons["resume"].right, hud.modal_buttons["save"].x)
                self.assertLess(hud.modal_buttons["resume"].bottom, hud.modal_buttons["settings"].y)
            hud.draw_pause_or_gameover(
                srf_m, "GAMEOVER", "victory", "none", p1, camp, 5, 3200, 3, difficulty="hard", player2=p2
            )
            self.assertEqual(set(hud.modal_buttons.keys()), {"endless", "restart", "title"})
            hud.draw_tutorial_modal(srf_m, "hard")
            self.assertLessEqual(hud.tutorial_close_rect.bottom, hud.tutorial_box_rect.bottom)

        # 2. Archer smooth preview_angle + aim_lock_timer prevents strafe-shooting flicker
        world = WorldMap()
        archer = Player("archer", x=float(CAMP_CENTER_X), y=float(CAMP_CENTER_Y))
        archer.facing_angle = 0.0
        archer.preview_angle = 0.0
        archer.aim_lock_timer = 0.25
        # Moving left while aim_lock_timer > 0 keeps facing_angle locked to target (0.0)
        archer.update(0.05, -1.0, 0.0, world)
        self.assertAlmostEqual(archer.facing_angle, 0.0, places=4)
        self.assertGreater(archer.aim_lock_timer, 0.0)
        # Once aim_lock expires, facing_angle turns to pi, and preview_angle interpolates smoothly (not instant snap)
        archer.aim_lock_timer = 0.0
        archer.update(0.05, -1.0, 0.0, world)
        self.assertAlmostEqual(abs(archer.facing_angle), math.pi, places=3)
        self.assertGreater(abs(archer.preview_angle), 0.1)
        self.assertLess(abs(archer.preview_angle), math.pi - 0.1)

        # 3. Settings click handler & skill preview toggle default False
        g = Game.__new__(Game)
        g.screen = sys.modules["pygame"].Surface((1280, 720))
        g.sound = SoundManager()
        g.hud = hud
        g.world_map = world
        g.fog = FogOfWar()
        g.day_cycle = DayNightCycle()
        g.camp = camp
        g.particles = ParticleSystem()
        g.player = archer
        g.player2 = p2
        g.two_player_mode = True
        g.state = "PLAYING"
        g.title_screen = "SETTINGS"
        g.show_settings_modal = False
        g.show_skill_preview = False
        g.difficulty = "normal"
        g.is_fullscreen = False
        g.elapsed = 1.0
        g.cam_x = float(CAMP_CENTER_X - 640)
        g.cam_y = float(CAMP_CENTER_Y - 360)
        g.toast_text = None
        g.toast_timer = 0.0
        g.skill_vfxs = []
        g._skill_preview_cache = {}
        g._skill_vfx_cache = {}
        g.animals = []
        g.projectiles = []

        g._handle_settings_click("skill_preview")
        self.assertTrue(g.show_skill_preview)
        g._draw_skill_range_and_vfx()
        g._handle_settings_click("difficulty")
        self.assertEqual(g.difficulty, "hard")
        g._handle_settings_click("done")
        self.assertEqual(g.title_screen, "MAIN")

        # 4. Rectangular 2P leash helper gives wide 16:9 horizontal freedom while clamping excess dx/dy
        world.sync_unlocks(10)
        g.player.x, g.player.y = float(CAMP_CENTER_X - 480), float(CAMP_CENTER_Y)
        g.player2.x, g.player2.y = float(CAMP_CENTER_X + 480), float(CAMP_CENTER_Y)
        # 960px horizontal separation fits inside 1280 - 160 = 1120px max_dx -> no pull!
        max_dx, max_dy = g._get_2p_leash_bounds()
        self.assertLessEqual(abs(g.player2.x - g.player.x), max_dx)
        self.assertGreater(abs(g.player2.x - g.player.x), 590.0)  # much wider than old circular 590px limit
        self.assertAlmostEqual(max_dx, 1120.0)
        self.assertAlmostEqual(max_dy, 550.0)

        # 5. Symmetric SETUP P2 buttons, portrait cache, zero tofu symbols, and 2P right-side HUD + top-right minimap
        srf_720 = sys.modules["pygame"].Surface((1280, 720))
        hud._portrait_cache.clear()
        hud.draw_title_overlay(srf_720, "warrior", True, two_player_mode=True, selected_class_p2="mage", title_screen="SETUP")
        portrait_snap = dict(hud._portrait_cache)
        self.assertEqual(len(portrait_snap), 5)
        hud.draw_title_overlay(srf_720, "archer", True, two_player_mode=True, selected_class_p2="archer", title_screen="SETUP")
        for pk, psurf in portrait_snap.items():
            self.assertIs(hud._portrait_cache[pk], psurf)
        for cls_k in HERO_CLASS_ORDER:
            self.assertEqual(hud.class_rects[cls_k].x, hud.class_rects_p2[cls_k].x)
            self.assertEqual(hud.class_rects[cls_k].width, hud.class_rects_p2[cls_k].width)
            self.assertLess(hud.class_rects[cls_k].bottom, hud.class_rects_p2[cls_k].y)

        # Verify 1P bottom-right minimap vs 2P top-right minimap + bottom-right P2 HUD (incl. active skill buff)
        p2.skill_active_timer = 3.2
        hud._draw_circular_minimap(srf_720, p1, camp, FogOfWar(), [], [], [], [], 1.0, [], player2=None, top_right=False)
        hud._draw_circular_minimap(srf_720, p1, camp, FogOfWar(), [], [], [], [], 1.0, [], player2=p2, top_right=True)
        hud.draw(srf_720, p1, camp, DayNightCycle(), "第 10/10 環・蝕林禁核", None, 1200, 2, FogOfWar(), [], [], None, elapsed=1.0, player2=p2)
        p2.skill_active_timer = 0.0
        hud._sync_scale(1920, 1080)
        self.assertEqual(len(hud._portrait_cache), 0)

        # Verify zero tofu glyphs in ui_hud.py, camp.py, and game.py
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for fname in ("ui_hud.py", "camp.py", "game.py"):
            with open(os.path.join(base_dir, fname), encoding="utf-8") as fh:
                src = fh.read()
            for bad_ch in ("▶", "★", "▲", "•", "⚠"):
                self.assertNotIn(bad_ch, src, f"Found tofu glyph {bad_ch!r} in {fname}")

        # 6. Pause secondary button pixel-exact right alignment & save toast feedback across 3 resolutions
        for sz in ((960, 600), (1280, 720), (1920, 1080)):
            srf = sys.modules["pygame"].Surface(sz)
            hud.draw_pause_or_gameover(
                srf,
                "PAUSED",
                "none",
                "none",
                p1,
                camp,
                3,
                1500,
                1,
                difficulty="hard",
                player2=p2,
                toast_text="已儲存進度至本地 JSON",
            )
            box_w = hud._s(780)
            pad_x = hud._s(24)
            expected_left = sz[0] // 2 - box_w // 2 + pad_x
            expected_right = expected_left + (box_w - pad_x * 2)
            self.assertEqual(hud.modal_buttons["settings"].x, expected_left)
            self.assertEqual(hud.modal_buttons["title"].right, expected_right)

        # 7. In-game settings overlay label & start_new_game clears residual settings toast
        hud.draw_settings_overlay(
            sys.modules["pygame"].Surface((1280, 720)),
            muted=True,
            is_fullscreen=False,
            difficulty="hard",
            show_skill_preview=True,
            in_game=True,
        )
        self.assertIn("difficulty", hud.settings_rects)
        g.selected_class = "warrior"
        g.selected_class_p2 = "mage"
        g.trees = []
        g.chests = []
        g.drops = []
        g.mercenaries = []
        g.lumberjacks = []
        g.toast_text = "技能範圍常駐預覽：開啟"
        g.toast_timer = 2.5
        g.start_new_game()
        self.assertIsNone(g.toast_text)
        self.assertEqual(g.toast_timer, 0.0)


if __name__ == "__main__":
    unittest.main()
