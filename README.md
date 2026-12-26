# Forest Adventure — 10-Ring Circular Survival

2D 俯視角圓形森林生存動作遊戲（Python + `pygame-ce` 物件導向架構），支援 **單人（1P）** 與 **同機雙人合作（2P Co-op）**。

## 特色亮點

- **十環圓形地圖（`5400 × 5400`）**：隨營地熔爐升至 `Lv.10` 逐環解鎖外圍森林與迷霧，通關後可挑戰無盡模式。
- **五大英雄職業**：戰士、弓箭手、法師、刺客、坦克，各自具備獨特體質、自動攻擊特性與主動技能。
- **八座營地設施與夥伴系統**：熔爐、圍牆、箭塔、武器、防具、背包、移速、體力回復皆可升至 `Lv.10`，並可招募伐木工與英雄傭兵。
- **晝夜獸潮與五階 Boss**：白天採集建設、夜晚守城禦敵，依序迎戰 Alpha、Beta、Gamma、Delta 霜羽梟王與 Omega 蝕林古樹王。
- **四段難度與法球掉寶**：提供簡單（`0.5x`）、普通（`0.75x`）、困難（`1.0x`）、極難（`1.5x`）四種難度；以法師法球擊殺敵對生物或擊敗古樹王可獲得永久屬性強化寶箱。
- **同機雙人合作（2P Co-op）**：共享營地資源與升級、視窗矩形距離牽引，並支援隊友倒地救援與自動復活機制。

## 專案結構

```text
.
├── AGENTS.md                  # 四角色 Agent 開發協作規範
├── README.md
├── .gitignore
└── python_game/
    ├── main.py                # 遊戲進入點
    ├── game.py                # 主迴圈、狀態機與雙人控制
    ├── settings.py            # 10 環地圖、職業、難度與升級數值表
    ├── player.py              # 玩家職業、衝刺無敵、主動技與裝備加成
    ├── camp.py                # 營地熔爐、卸貨圈與 8 座設施踩點
    ├── companion.py           # 英雄傭兵與伐木工 AI
    ├── defense.py             # 圍牆、自動箭塔與投射物
    ├── resource.py            # 資源節點、野生動物、五階 Boss 與寶箱
    ├── fog.py                 # 雙層戰爭迷霧與舊存檔遷移
    ├── world_map.py           # 10 環幾何與日夜循環
    ├── ui_hud.py              # 分層主選單、自適應 HUD、暫停與教學介面
    ├── particle.py            # 粒子與浮動文字特效
    ├── sound_manager.py       # 程式波形合成音效
    ├── save_manager.py        # 本地 JSON 存檔讀寫
    ├── assets/                # 營地設施 2D 插畫圖示
    ├── tests/
    │   └── test_game_logic.py # 18 項核心邏輯與介面單元測試
    └── requirements.txt
```

## 快速開始

### 1. 安裝相依套件

```bash
pip install -r python_game/requirements.txt
```

### 2. 啟動遊戲

```bash
python -m python_game.main
```

### 3. 執行單元測試

```bash
python -m unittest discover -s python_game/tests -v
```

## 基本操作

| 動作 | 單人（1P） | 雙人 P1 | 雙人 P2 |
| --- | --- | --- | --- |
| 移動（靠近自動採集／攻擊） | `WASD` 或 `方向鍵` | `WASD` | `方向鍵` |
| 衝刺閃避（附無敵幀） | `Space` / `Shift` | `Space` / `LShift` | `RShift` / `Enter` |
| 職業主動技能 | `Q` / `E` | `Q` / `E` | `/` / `RCtrl` / `Num 0` |

- `P` / `Esc`：暫停與查看設施／裝備總覽
- `H`：開啟／關閉完整教學視窗
- `F5`：快速儲存進度至本地 `save_data.json`
- `F11` / `Alt+Enter`：切換原生全螢幕
- `M`：靜音切換
