# Forest Adventure (Pygame OOP Edition · 10-Ring Circular Survival · 1P / 2P Co-op)

2D 俯視角生存建造動作遊戲，採用嚴謹的 Python 物件導向模組架構，所有核心系統彼此區隔並配有完整的 2D 建築插畫圖示資源 (`assets/*.jpg`)，支援單人遊玩與同機雙人合作（2P Co-op）、10 環地圖、5 階 Boss 與四段難度倍率 (`0.5x / 0.75x / 1.0x / 1.5x`)。

## Module Structure

- `main.py` — 主程式進入點。
- `settings.py` — 圓形 10 環地帶 (`5400x5400`)、5 種英雄職業、8 項 `Lv.10` 升級數值表、四段難度倍率 (`0.5 / 0.75 / 1.0 / 1.5`)、野外裝備寶箱與夜間五階 Boss 波次公式。
- `player.py` — `Player` 類別：5 大職業體質、閃避衝刺無敵幀、`[Q]` 職業主動技、寒霜緩速／根須定身（衝刺解脫）、雙人倒地救援與裝備加成系統。
- `companion.py` — `MercenaryCompanion` 與 `LumberjackWorker`：隨夜晚數增加於營地招募的未選職業傭兵夥伴，以及白天自動伐木搬運、夜晚避難的伐木工。
- `camp.py` — `Camp` / `UpgradePad` / `MercPad` / `LumberjackPad`：營地熔爐血量、隨熔爐擴張的庭院半徑、支援雙人獨立卸貨計時與 8 座具 2D 建築圖示的 `Lv.10` 升級踩點。
- `defense.py` — `WallSegment`、`ArrowTower`、`Projectile`：營地外圍圍牆、自動箭塔與投射物系統（含法球、箭矢、寒霜冰錐與荊棘彈幕）。
- `resource.py` — `TreeNode`、`AnimalEntity`、`DroppedItem`、`EquipmentChest`：野豬/狼/熊、Alpha(Lv.4)/Beta(Lv.6)/Gamma(Lv.8)/Delta 霜羽梟王(Lv.9)/Omega 蝕林古樹王(Lv.10) 五階 Boss、6 秒脫戰回血與隨機裝備寶箱。
- `fog.py` — `FogOfWar`：雙層視野迷霧（未探索全遮蔽＋已探索動態視野圈），並相容舊版 `4400x4400` 存檔座標與迷霧網格自動遷移。
- `world_map.py` — `WorldMap` 與 `DayNightCycle`：10 同心圓環地圖與晝夜光影循環。
- `ui_hud.py` — 1P/2P 選職與難度標題介面、Minecraft 風格自適應 HUD、迷霧同步圓形雷達、完整新手教學 (`[H]`) 與可點擊暫停/結算介面。
- `sound_manager.py` / `particle.py` / `save_manager.py` — 合成 WAV 音效、粒子系統與 v5 JSON 本地存檔（支援 1P/2P、寶箱狀態與舊檔遷移）。

## Controls

| Key | Action |
| --- | --- |
| `WASD`（單人亦支援方向鍵） | P1 移動角色並自動採集 / 遠程射擊 / 近戰斬擊（戰士、坦克具範圍順劈） |
| `Space` / `LShift` | P1 閃避衝刺（含無敵幀，可掙脫根須定身） |
| `Q` / `E` | P1 施放職業主動技能 |
| 方向鍵 (`↑↓←→`) | 2P 模式：P2 移動角色並自動戰鬥／採集 |
| `RShift` / `Enter` | 2P 模式：P2 閃避衝刺（含無敵幀，可掙脫根須定身） |
| `/` / `RCtrl` / `Num 0` | 2P 模式：P2 施放職業主動技能 |
| `1`–`5` | 標題畫面快速切換 P1 職業（戰士/弓箭手/法師/刺客/坦克） |
| `H` | 開啟／關閉完整新手攻略與操作教學（閱讀時自動暫停） |
| `Tab` | 收合／展開左上角互動新手任務卡 |
| `F11` / `Alt+Enter` | 切換原生全螢幕（UI 等比縮放） |
| `P` / `Esc` | 暫停與檢視 8 項 `Lv.10` 設施與野外寶箱裝備總覽 |
| `M` | 靜音切換 |
| `F5` | 儲存進度至 `save_data.json` |

## Run Locally

```bash
pip install -r requirements.txt
python main.py
```

## Run Unit Tests

```bash
python -m unittest discover -s python_game/tests -v
```
