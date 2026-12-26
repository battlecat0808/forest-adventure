"""Global configuration, 10-ring geometry, 5 Hero Classes, and Lv.10 upgrade tables for Forest Adventure."""

import math
import os
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

SCREEN_WIDTH: int = 1280
SCREEN_HEIGHT: int = 720
FPS: int = 60
TITLE: str = "Forest Adventure - 10-Ring Circular Survival"

# Circular 10-Ring World Geometry (5400 x 5400)
WORLD_WIDTH: int = 5400
WORLD_HEIGHT: int = 5400
WORLD_RADIUS: int = 2620
CAMP_CENTER_X: int = 2700
CAMP_CENTER_Y: int = 2700
CAMP_HEAL_PCT_PER_SEC: float = 0.12
COMPANION_HEAL_PCT_PER_SEC: float = 0.20
MAX_UPGRADE_LEVEL: int = 10

# Dodge Dash & Stamina
MAX_STAMINA: float = 100.0
DASH_DURATION: float = 0.18
DASH_SPEED: float = 660.0
DASH_IFRAMES: float = 0.25

# Day / Night Cycle (95s full cycle)
DAY_DURATION_SEC: float = 48.0
DUSK_DURATION_SEC: float = 10.0
NIGHT_DURATION_SEC: float = 37.0
FULL_CYCLE_SEC: float = DAY_DURATION_SEC + DUSK_DURATION_SEC + NIGHT_DURATION_SEC

# Drops & Companion Cargo
DROPPED_ITEM_LIFETIME: float = 30.0
LUMBERJACK_CARGO_CAPACITY: int = 12
MERCENARY_CARGO_CAPACITY: int = 14

# Camp Courtyard Radius scales directly with Camp Furnace Lv.1 .. Lv.10
CAMP_COURTYARD_BY_LEVEL: Tuple[int, ...] = (215, 240, 268, 296, 324, 352, 380, 410, 442, 476)

ASSETS_DIR: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SAVE_FILE_PATH: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_data.json")

FACILITY_ICON_FILES: Dict[str, str] = {
    "furnace": "furnace.jpg",
    "wall": "wall.jpg",
    "tower": "tower.jpg",
    "weapon": "weapon.jpg",
    "armor": "armor.jpg",
    "backpack": "backpack.jpg",
    "boots": "boots.jpg",
    "boost": "boost.jpg",
}

_ICON_CACHE: Dict[str, Optional[object]] = {}
_FONT_CACHE: Dict[Tuple[int, bool], object] = {}
_RADIAL_MASK_CACHE: Dict[Tuple[int, int, int], object] = {}


def load_ui_font(size: int, bold: bool = False):
    """Load a crisp CJK-capable font across Windows (JhengHei), macOS (PingFang), and Linux (Noto/WQY)."""
    cache_key = (size, bold)
    if cache_key in _FONT_CACHE:
        return _FONT_CACHE[cache_key]

    import pygame

    font_cls = getattr(getattr(pygame, "font", None), "Font", None)
    if not isinstance(font_cls, type) or font_cls is object:
        # Headless unittest pygame stub fallback
        f = pygame.font.SysFont("arial", size, bold=bold)
        _FONT_CACHE[cache_key] = f
        return f

    win_dir = os.environ.get("WINDIR", r"C:\Windows")
    win_fonts = os.path.join(win_dir, "Fonts")
    candidates = [
        # Windows Traditional Chinese & CJK fonts
        os.path.join(win_fonts, "msjhbd.ttc" if bold else "msjh.ttc"),
        os.path.join(win_fonts, "msjh.ttc"),
        os.path.join(win_fonts, "msjhbd.ttc"),
        os.path.join(win_fonts, "mingliub.ttc" if bold else "mingliu.ttc"),
        os.path.join(win_fonts, "mingliu.ttc"),
        os.path.join(win_fonts, "kaiu.ttf"),
        os.path.join(win_fonts, "msyhbd.ttc" if bold else "msyh.ttc"),
        os.path.join(win_fonts, "msyh.ttc"),
        os.path.join(win_fonts, "simsun.ttc"),
        # macOS CJK fonts
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        # Linux CJK fonts
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansTC-Bold.otf" if bold else "/usr/share/fonts/opentype/noto/NotoSansTC-Regular.otf",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    ]

    def _supports_cjk(font_obj) -> bool:
        try:
            metrics = font_obj.metrics("營")
            return bool(metrics and metrics[0] is not None)
        except Exception:
            return True

    for path in candidates:
        if path and os.path.isfile(path):
            try:
                f = pygame.font.Font(path, size)
                if bold and hasattr(f, "set_bold") and "bd" not in os.path.basename(path).lower():
                    f.set_bold(True)
                if _supports_cjk(f):
                    _FONT_CACHE[cache_key] = f
                    return f
            except Exception:
                continue

    sys_names = (
        "microsoftjhenghei,microsoftjhengheiui,pingfangtc,notosanstc,"
        "notosanscjktc,notosanscjk,wenquanyizenhei,simhei,mingliu,arialunicode"
    )
    for name in sys_names.split(","):
        try:
            matched = pygame.font.match_font(name, bold=bold)
            if matched:
                f = pygame.font.Font(matched, size)
                if _supports_cjk(f):
                    _FONT_CACHE[cache_key] = f
                    return f
        except Exception:
            continue

    f = pygame.font.SysFont(sys_names, size, bold=bold)
    _FONT_CACHE[cache_key] = f
    return f


def get_radial_mask(radius: int, center_alpha: int = 0, edge_alpha: int = 255):
    """Return a cached soft radial mask (white RGB, smoothstep alpha) for BLEND_RGBA_MIN fog/lighting."""
    r = max(2, int(radius))
    cache_key = (r, center_alpha, edge_alpha)
    if cache_key in _RADIAL_MASK_CACHE:
        return _RADIAL_MASK_CACHE[cache_key]

    import pygame

    size = r * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((255, 255, 255, edge_alpha))

    steps = 26
    for i in range(steps):
        t = i / (steps - 1)
        s = t * t * (3.0 - 2.0 * t)
        a = int(edge_alpha + (center_alpha - edge_alpha) * s)
        cur_r = max(1, int(round(r * (1.0 - t * 0.48))))
        pygame.draw.circle(surf, (255, 255, 255, a), (r, r), cur_r)

    core_r = max(1, int(round(r * 0.52)))
    pygame.draw.circle(surf, (255, 255, 255, center_alpha), (r, r), core_r)
    _RADIAL_MASK_CACHE[cache_key] = surf
    return surf


def load_facility_icon(key: str, size: int = 54):
    """Load and cache 2D building icon surface gracefully (None if headless test or missing)."""
    cache_key = f"{key}:{size}"
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]
    filename = FACILITY_ICON_FILES.get(key)
    if not filename:
        _ICON_CACHE[cache_key] = None
        return None
    full_path = os.path.join(ASSETS_DIR, filename)
    try:
        import pygame  # local import so pure logic tools work cleanly

        if not os.path.isfile(full_path) or not hasattr(pygame, "image"):
            _ICON_CACHE[cache_key] = None
            return None
        surf = pygame.image.load(full_path)
        if hasattr(pygame, "transform") and hasattr(pygame.transform, "smoothscale"):
            surf = pygame.transform.smoothscale(surf, (size, size))
        _ICON_CACHE[cache_key] = surf
        return surf
    except Exception:
        _ICON_CACHE[cache_key] = None
        return None


# Colors (RGB)
C_WHITE: Tuple[int, int, int] = (246, 243, 234)
C_DARK_PANEL: Tuple[int, int, int] = (16, 30, 21)
C_PANEL_BORDER: Tuple[int, int, int] = (71, 107, 83)
C_GOLD: Tuple[int, int, int] = (245, 194, 82)
C_WOOD_BROWN: Tuple[int, int, int] = (214, 146, 73)
C_MEAT_RED: Tuple[int, int, int] = (224, 92, 92)
C_GREEN_HP: Tuple[int, int, int] = (74, 222, 128)
C_RED_HP: Tuple[int, int, int] = (239, 68, 68)
C_CYAN_DASH: Tuple[int, int, int] = (34, 211, 238)
C_TEXT_MUTED: Tuple[int, int, int] = (182, 200, 187)
C_BOSS_BAR: Tuple[int, int, int] = (250, 204, 21)
C_SKY_DAY: Tuple[int, int, int] = (253, 224, 71)
C_SKY_NIGHT: Tuple[int, int, int] = (248, 113, 113)


@dataclass(frozen=True)
class RingBand:
    ring: int
    min_radius: float
    max_radius: float
    required_camp_level: int
    name: str
    zh_name: str
    ground_color: Tuple[int, int, int]
    patch_color: Tuple[int, int, int]


RING_BANDS: Tuple[RingBand, ...] = (
    RingBand(1, 0, 360, 1, "Camp Sanctuary", "營地聖所", (53, 102, 67), (84, 146, 94)),
    RingBand(2, 360, 600, 1, "Sunlit Meadow", "晨光草坪", (47, 91, 60), (72, 132, 86)),
    RingBand(3, 600, 850, 2, "Pine Woods", "蒼松林地", (41, 81, 56), (60, 114, 78)),
    RingBand(4, 850, 1100, 3, "Timber Ridge", "古木高坡", (36, 71, 54), (52, 98, 74)),
    RingBand(5, 1100, 1360, 4, "Mist Wolf Den", "迷霧狼窟", (31, 62, 52), (46, 86, 72)),
    RingBand(6, 1360, 1620, 5, "Grizzly Canyon", "灰熊峽谷", (27, 53, 50), (42, 76, 72)),
    RingBand(7, 1620, 1870, 6, "Shadow Elderwood", "幽暗古林", (23, 44, 46), (38, 66, 68)),
    RingBand(8, 1870, 2120, 8, "Gamma Apex Hollow", "伽瑪禁域", (19, 34, 41), (34, 52, 64)),
    RingBand(9, 2120, 2370, 9, "Frostfeather Spire", "霜羽冰原", (24, 44, 62), (46, 78, 104)),
    RingBand(10, 2370, 2620, 10, "Primordial Blightwood", "蝕林禁核", (28, 22, 38), (52, 36, 68)),
)


@dataclass(frozen=True)
class HeroClassConfig:
    key: str
    name: str
    zh_name: str
    role_tag: str
    color: Tuple[int, int, int]
    max_hp: float
    damage_mult: float
    speed_mult: float
    attack_range: float
    attack_cooldown: float
    aoe_radius: float
    is_ranged: bool
    skill_name: str
    skill_desc: str
    skill_cooldown: float


HERO_CLASSES: Dict[str, HeroClassConfig] = {
    "mage": HeroClassConfig(
        key="mage",
        name="Mage",
        zh_name="法師",
        role_tag="遠程範圍 AoE",
        color=(168, 85, 247),
        max_hp=95.0,
        damage_mult=1.02,
        speed_mult=1.0,
        attack_range=255.0,
        attack_cooldown=0.42,
        aoe_radius=92.0,
        is_ranged=True,
        skill_name="混亂迷霧",
        skill_desc="同心圓內敵人迷惑 2s 並自相殘殺",
        skill_cooldown=11.0,
    ),
    "archer": HeroClassConfig(
        key="archer",
        name="Archer",
        zh_name="弓箭手",
        role_tag="遠程單體高傷",
        color=(34, 197, 94),
        max_hp=88.0,
        damage_mult=1.50,
        speed_mult=1.06,
        attack_range=340.0,
        attack_cooldown=0.34,
        aoe_radius=0.0,
        is_ranged=True,
        skill_name="萬箭齊發",
        skill_desc="向四周齊射 16 支穿透強擊箭雨",
        skill_cooldown=9.5,
    ),
    "warrior": HeroClassConfig(
        key="warrior",
        name="Warrior",
        zh_name="戰士",
        role_tag="傷害血量適中",
        color=(245, 158, 11),
        max_hp=130.0,
        damage_mult=1.15,
        speed_mult=1.0,
        attack_range=80.0,
        attack_cooldown=0.32,
        aoe_radius=56.0,
        is_ranged=False,
        skill_name="戰吼震盪",
        skill_desc="暈眩周圍敵人 2s 並恢復 20% 血量",
        skill_cooldown=10.5,
    ),
    "assassin": HeroClassConfig(
        key="assassin",
        name="Assassin",
        zh_name="刺客",
        role_tag="高爆傷害・低血量",
        color=(225, 29, 72),
        max_hp=74.0,
        damage_mult=1.72,
        speed_mult=1.15,
        attack_range=74.0,
        attack_cooldown=0.24,
        aoe_radius=0.0,
        is_ranged=False,
        skill_name="暗影突襲",
        skill_desc="隱形回血 10% + 加速加傷 2s；擊殺減 50% 剩餘 CD",
        skill_cooldown=12.0,
    ),
    "tank": HeroClassConfig(
        key="tank",
        name="Tank",
        zh_name="坦克",
        role_tag="極高血量・低基傷",
        color=(56, 189, 248),
        max_hp=195.0,
        damage_mult=0.72,
        speed_mult=0.94,
        attack_range=76.0,
        attack_cooldown=0.36,
        aoe_radius=48.0,
        is_ranged=False,
        skill_name="鋼鐵嘲諷",
        skill_desc="吸取周圍敵人仇恨，獲得 50% 減傷與 50% 增傷 5s",
        skill_cooldown=13.0,
    ),
}

HERO_CLASS_ORDER: Tuple[str, ...] = ("warrior", "archer", "mage", "assassin", "tank")


@dataclass(frozen=True)
class DifficultyConfig:
    key: str
    zh_name: str
    raider_mult: float
    color: Tuple[int, int, int]
    desc: str


DIFFICULTY_LEVELS: Dict[str, DifficultyConfig] = {
    "easy": DifficultyConfig("easy", "簡單", 0.50, (74, 222, 128), "獸潮血量與傷害 0.5x"),
    "normal": DifficultyConfig("normal", "普通", 0.75, (56, 189, 248), "獸潮血量與傷害 0.75x"),
    "hard": DifficultyConfig("hard", "困難", 1.00, (245, 158, 11), "獸潮血量與傷害 1.0x"),
    "extreme": DifficultyConfig("extreme", "極難", 1.50, (239, 68, 68), "獸潮血量與傷害 1.5x"),
}

DIFFICULTY_ORDER: Tuple[str, ...] = ("easy", "normal", "hard", "extreme")


# 8 Upgrade Facilities (Max Lv.10): (level, wood_cost, meat_cost, value, label)
UpgradeEntry = Tuple[int, int, int, float, str]

UPGRADE_TABLES: Dict[str, List[UpgradeEntry]] = {
    "furnace": [
        (1, 0, 0, 450, "營火 Lv.1"),
        (2, 10, 4, 700, "擴張營地・解鎖第3環"),
        (3, 22, 10, 980, "擴張營地・解鎖第4環"),
        (4, 36, 18, 1300, "解鎖第5環(Alpha王)"),
        (5, 54, 28, 1650, "擴張營地・解鎖第6環"),
        (6, 75, 42, 2050, "解鎖第7環(Beta王)"),
        (7, 100, 58, 2500, "堡壘熔爐 Lv.7"),
        (8, 135, 80, 3100, "解鎖第8環(Gamma王)"),
        (9, 180, 110, 3850, "解鎖第9環(Delta梟王)"),
        (10, 235, 150, 4800, "解鎖第10環(Omega古樹王)"),
    ],
    "wall": [
        (1, 0, 0, 0, "無圍牆"),
        (2, 10, 2, 160, "木柵圍牆(12段)"),
        (3, 20, 6, 240, "加固木牆(14段)"),
        (4, 34, 12, 340, "鐵釘拒馬(14段)"),
        (5, 50, 18, 460, "石砌護牆(16段)"),
        (6, 68, 26, 600, "鋼鐵城牆(16段)"),
        (7, 90, 36, 780, "重裝稜堡(18段)"),
        (8, 118, 50, 1000, "聖域神牆(20段)"),
        (9, 152, 68, 1280, "霜鐵壁壘(22段)"),
        (10, 195, 92, 1600, "永恆星牆(24段)"),
    ],
    "tower": [
        (1, 0, 0, 0, "無箭塔"),
        (2, 12, 4, 2, "2座哨塔"),
        (3, 24, 10, 3, "3座哨塔"),
        (4, 38, 16, 4, "4座重弩塔"),
        (5, 54, 24, 5, "5座連弩塔"),
        (6, 72, 34, 6, "6座精鋼塔"),
        (7, 96, 46, 7, "7座鷹眼塔"),
        (8, 124, 62, 8, "8座聖光塔"),
        (9, 158, 82, 9, "9座霜星塔"),
        (10, 200, 108, 10, "10座神諭塔"),
    ],
    "weapon": [
        (1, 0, 0, 15, "基礎武器"),
        (2, 8, 2, 23, "精鐵鍛造"),
        (3, 16, 6, 33, "淬火利刃"),
        (4, 28, 12, 46, "秘銀武裝"),
        (5, 42, 20, 62, "曜石神兵"),
        (6, 58, 30, 80, "龍焰戰武"),
        (7, 78, 42, 102, "星辰附魔"),
        (8, 104, 58, 130, "傳說宗師"),
        (9, 136, 78, 162, "霜滅聖兵"),
        (10, 175, 104, 200, "破曉神器"),
    ],
    "armor": [
        (1, 0, 0, 0, "0% 減傷"),
        (2, 8, 4, 10, "10% 減傷"),
        (3, 16, 8, 18, "18% 減傷"),
        (4, 26, 14, 26, "26% 減傷"),
        (5, 38, 22, 34, "34% 減傷"),
        (6, 54, 32, 42, "42% 減傷"),
        (7, 74, 44, 49, "49% 減傷"),
        (8, 98, 60, 56, "56% 減傷"),
        (9, 128, 80, 62, "62% 減傷"),
        (10, 165, 106, 68, "68% 減傷"),
    ],
    "backpack": [
        (1, 0, 0, 16, "容量 16"),
        (2, 6, 2, 26, "容量 26"),
        (3, 14, 5, 38, "容量 38"),
        (4, 24, 10, 52, "容量 52"),
        (5, 36, 16, 68, "容量 68"),
        (6, 50, 24, 86, "容量 86"),
        (7, 68, 34, 108, "容量 108"),
        (8, 90, 46, 135, "容量 135"),
        (9, 118, 62, 168, "容量 168"),
        (10, 152, 82, 205, "容量 205"),
    ],
    "boots": [
        (1, 0, 0, 235, "235 移速"),
        (2, 6, 3, 265, "265 移速"),
        (3, 14, 7, 295, "295 移速"),
        (4, 24, 12, 325, "325 移速"),
        (5, 36, 18, 355, "355 移速"),
        (6, 50, 26, 385, "385 移速"),
        (7, 68, 36, 415, "415 移速"),
        (8, 90, 48, 450, "450 移速"),
        (9, 118, 64, 485, "485 移速"),
        (10, 152, 84, 520, "520 移速"),
    ],
    "boost": [
        (1, 0, 0, 42, "42/s 回復"),
        (2, 6, 3, 54, "54/s 回復"),
        (3, 14, 7, 68, "68/s 回復"),
        (4, 24, 12, 84, "84/s 回復"),
        (5, 36, 18, 100, "100/s 回復"),
        (6, 50, 26, 118, "118/s 回復"),
        (7, 66, 36, 136, "136/s 回復"),
        (8, 88, 48, 160, "160/s 回復"),
        (9, 116, 64, 186, "186/s 回復"),
        (10, 150, 84, 215, "215/s 回復"),
    ],
}


def get_camp_courtyard_radius(camp_level: int) -> float:
    idx = max(0, min(len(CAMP_COURTYARD_BY_LEVEL) - 1, camp_level - 1))
    return float(CAMP_COURTYARD_BY_LEVEL[idx])


def get_camp_heal_per_sec(max_hp: float) -> float:
    return max_hp * CAMP_HEAL_PCT_PER_SEC


def get_unload_config(backpack_level: int) -> Tuple[float, int]:
    lvl = max(1, min(MAX_UPGRADE_LEVEL, backpack_level))
    interval = round(max(0.04, 0.09 - (lvl - 1) * 0.007), 3)
    batch_size = max(1, math.ceil(lvl * 0.75))
    return (interval, batch_size)


def can_upgrade_facility(key: str, current_level: int, furnace_level: int) -> bool:
    if current_level >= MAX_UPGRADE_LEVEL:
        return False
    if key == "furnace":
        return True
    return current_level < furnace_level


def get_dash_cost_for_boost(boost_level: int) -> float:
    return max(17.5, 40.0 - (boost_level - 1) * 2.5)


def get_armor_bonus_hp(armor_level: int) -> float:
    return float((armor_level - 1) * 24)


def get_wall_segment_count(wall_level: int) -> int:
    if wall_level <= 1:
        return 0
    counts = (0, 0, 12, 14, 14, 16, 16, 18, 20, 22, 24)
    return counts[wall_level] if wall_level < len(counts) else 24


def get_tower_stats(tower_level: int) -> Dict[str, float]:
    if tower_level <= 1:
        return {"count": 0, "damage": 0.0, "range": 0.0, "cooldown": 99.0}
    return {
        "count": int(tower_level),
        "damage": float(round(9.0 + (tower_level - 2) * 4.5)),
        "range": 310.0 + (tower_level - 2) * 24.0,
        "cooldown": max(0.35, 1.15 - (tower_level - 2) * 0.1),
    }


def get_unlocked_max_radius(camp_level: int) -> float:
    max_r = float(RING_BANDS[1].max_radius)
    for band in RING_BANDS:
        if camp_level >= band.required_camp_level:
            max_r = max(max_r, float(band.max_radius))
    return max_r


def clamp_circular_position(x: float, y: float, radius: float, camp_level: int) -> Tuple[float, float]:
    max_r = max(120.0, get_unlocked_max_radius(camp_level) - radius)
    dx = x - CAMP_CENTER_X
    dy = y - CAMP_CENTER_Y
    dist = math.hypot(dx, dy)
    if dist > max_r and dist > 0.0:
        return (
            CAMP_CENTER_X + (dx / dist) * max_r,
            CAMP_CENTER_Y + (dy / dist) * max_r,
        )
    return (x, y)


def get_ring_at_point(x: float, y: float) -> RingBand:
    dist = math.hypot(x - CAMP_CENTER_X, y - CAMP_CENTER_Y)
    for band in RING_BANDS:
        if dist <= band.max_radius:
            return band
    return RING_BANDS[-1]


def get_mercenary_hire_cost(hired_count: int) -> Tuple[int, int]:
    return (18 + hired_count * 16, 10 + hired_count * 10)


def get_unlocked_mercenary_slots(night_wave: int) -> int:
    return min(4, max(0, night_wave))


def get_max_lumberjacks(camp_level: int) -> int:
    return max(1, min(MAX_UPGRADE_LEVEL, camp_level))


def get_lumberjack_hire_cost(hired_count: int) -> Tuple[int, int]:
    return (12 + hired_count * 10, 4 + hired_count * 4)


def get_upgrade_config(key: str, current_level: int) -> Optional[UpgradeEntry]:
    table = UPGRADE_TABLES[key]
    if current_level >= len(table):
        return None
    return table[current_level]


def draw_resource_cost_row(
    surface,
    small_font,
    cx: int,
    cy: int,
    wood_cost: int,
    meat_cost: int,
    wood_col: Tuple[int, int, int],
    meat_col: Tuple[int, int, int],
) -> None:
    """Draw [Wood Icon]:cost + [Meat Icon]:cost cleanly without text prefixes like W:/M: or 木/肉."""
    import pygame

    if small_font is None:
        return
    w_lbl = small_font.render(f":{wood_cost}", True, wood_col)
    m_lbl = small_font.render(f":{meat_cost}", True, meat_col)
    icon_w = 13
    gap = 6
    total_w = icon_w + 2 + w_lbl.get_width() + gap + icon_w + 2 + m_lbl.get_width()
    x = int(cx - total_w * 0.5)

    # Wood log mini icon
    pygame.draw.rect(surface, C_WOOD_BROWN, (x, cy - 4, 12, 8), border_radius=2)
    pygame.draw.rect(surface, (112, 70, 32), (x, cy - 4, 12, 8), 1, border_radius=2)
    x += icon_w + 2
    surface.blit(w_lbl, (x, cy - w_lbl.get_height() // 2))
    x += w_lbl.get_width() + gap

    # Meat steak mini icon
    pygame.draw.circle(surface, C_MEAT_RED, (x + 6, cy), 5)
    pygame.draw.circle(surface, (253, 224, 212), (x + 8, cy - 2), 2)
    x += icon_w + 2
    surface.blit(m_lbl, (x, cy - m_lbl.get_height() // 2))


def night_wave_scaling(wave: int, camp_level: int, difficulty: str = "hard") -> Dict[str, object]:
    effective_wave = max(1, wave)
    diff_cfg = DIFFICULTY_LEVELS.get(difficulty, DIFFICULTY_LEVELS["hard"])
    diff_mult = diff_cfg.raider_mult
    citadel_bonus = max(0, camp_level - 4)
    raider_count = 4 + effective_wave * 2 + citadel_bonus
    base_hp_mult = 1.0 + (effective_wave - 1) * 0.24
    base_dmg_mult = 1.0 + (base_hp_mult - 1.0) * 0.5
    hp_mult = round(base_hp_mult * diff_mult, 4)
    damage_mult = round(base_dmg_mult * diff_mult, 4)
    speed_mult = min(1.5, 1.0 + (effective_wave - 1) * 0.045)

    boss_tier = "none"
    boss_count = 0
    if effective_wave >= 15:
        boss_tier = "omega_boss"
        boss_count = 1 + (effective_wave - 15) // 2
    elif effective_wave >= 12:
        boss_tier = "delta_boss"
        boss_count = 1 + (effective_wave - 12) // 2
    elif effective_wave >= 9:
        boss_tier = "gamma_boss"
        boss_count = 1 + (effective_wave - 9) // 2
    elif effective_wave >= 6:
        boss_tier = "beta_boss"
        boss_count = 1 + (effective_wave - 6) // 2
    elif effective_wave >= 3:
        boss_tier = "alpha_boss"
        boss_count = 1 + (effective_wave - 3) // 2

    return {
        "raider_count": raider_count,
        "hp_mult": hp_mult,
        "damage_mult": damage_mult,
        "speed_mult": speed_mult,
        "boss_tier": boss_tier,
        "boss_count": boss_count,
        "difficulty": diff_cfg.key,
    }


# Wild Equipment Chest Rarities & Affix Pool
CHEST_RARITIES: Dict[str, Dict[str, object]] = {
    "rare": {
        "key": "rare",
        "zh_name": "精良",
        "color": (56, 189, 248),
        "weight": 62.0,
        "stat_mult": 1.0,
        "score": 80,
    },
    "epic": {
        "key": "epic",
        "zh_name": "史詩",
        "color": (192, 132, 252),
        "weight": 28.0,
        "stat_mult": 1.45,
        "score": 160,
    },
    "legendary": {
        "key": "legendary",
        "zh_name": "傳說",
        "color": (250, 204, 21),
        "weight": 10.0,
        "stat_mult": 2.0,
        "score": 300,
    },
}

WILD_EQUIPMENT_POOL: List[Dict[str, object]] = [
    {
        "id": "fang_charm",
        "name": "狂狼利刃符",
        "stat": "attack_pct",
        "stat_label": "攻擊",
        "base_value": 0.08,
        "unit": "%",
    },
    {
        "id": "vital_heart",
        "name": "古樹生命核",
        "stat": "max_hp",
        "stat_label": "血量上限",
        "base_value": 24.0,
        "unit": "HP",
    },
    {
        "id": "wind_anklet",
        "name": "疾風羽翼環",
        "stat": "speed_pct",
        "stat_label": "移速",
        "base_value": 0.06,
        "unit": "%",
    },
    {
        "id": "iron_pauldron",
        "name": "秘銀磐石甲",
        "stat": "armor_pct",
        "stat_label": "減傷",
        "base_value": 0.04,
        "unit": "%",
    },
    {
        "id": "chrono_orb",
        "name": "星辰秘法漏",
        "stat": "cdr_pct",
        "stat_label": "冷卻縮減",
        "base_value": 0.05,
        "unit": "%",
    },
]


MAGE_ORB_PROJECTILE_KINDS: Tuple[str, ...] = ("mage_bolt", "merc_mage")
MAGE_ORB_CHEST_DROP_CHANCE: float = 0.25
MAGE_ORB_BOSS_CHEST_DROP_CHANCE: float = 0.75


def should_drop_orb_chest(is_boss: bool = False, rng: Optional[random.Random] = None) -> bool:
    """Return True when a hostile creature killed by a magic orb drops an equipment chest."""
    gen = rng if rng is not None else random
    chance = MAGE_ORB_BOSS_CHEST_DROP_CHANCE if is_boss else MAGE_ORB_CHEST_DROP_CHANCE
    return gen.random() < chance


def roll_chest_rarity(ring: int, rng: Optional[random.Random] = None) -> str:
    """Roll a chest rarity weighted by forest ring (outer rings boost epic/legendary odds)."""
    gen = rng if rng is not None else random
    t = max(0, min(len(RING_BANDS) - 2, int(ring) - 2))
    weights = [
        ("rare", max(14.0, float(CHEST_RARITIES["rare"]["weight"]) - t * 6.5)),
        ("epic", float(CHEST_RARITIES["epic"]["weight"]) + t * 3.5),
        ("legendary", float(CHEST_RARITIES["legendary"]["weight"]) + t * 3.0),
    ]
    total = sum(w for _, w in weights)
    pick = gen.uniform(0.0, total)
    acc = 0.0
    for key, w in weights:
        acc += w
        if pick <= acc:
            return key
    return "rare"


def roll_chest_equipment(
    ring: int,
    rng: Optional[random.Random] = None,
    rarity: Optional[str] = None,
) -> Dict[str, object]:
    """Pure function rolling a random wild equipment drop scaled by ring & rarity."""
    gen = rng if rng is not None else random
    r_key = rarity if rarity in CHEST_RARITIES else roll_chest_rarity(ring, gen)
    r_cfg = CHEST_RARITIES[r_key]
    template = gen.choice(WILD_EQUIPMENT_POOL)

    stat_key = str(template["stat"])
    base_val = float(template["base_value"])
    mult = float(r_cfg["stat_mult"])
    if stat_key == "max_hp":
        value = float(round(base_val * mult))
        desc = f"{template['stat_label']} +{int(value)}"
    else:
        value = round(base_val * mult, 3)
        desc = f"{template['stat_label']} +{int(round(value * 100))}%"

    return {
        "id": str(template["id"]),
        "name": f"{r_cfg['zh_name']}·{template['name']}",
        "base_name": str(template["name"]),
        "rarity": r_key,
        "rarity_zh": str(r_cfg["zh_name"]),
        "color": r_cfg["color"],
        "stat": stat_key,
        "value": value,
        "desc": desc,
        "ring": int(ring),
        "score": int(r_cfg["score"]),
    }
