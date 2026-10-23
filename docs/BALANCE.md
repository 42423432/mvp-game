# 平衡实测（docs/BALANCE.md）

## 机器人策略

`tools/smoke_headless.py` 用三种策略各跑 N 局，全部通过 `BackendPort` 之外的纯领域接口驱动（不需要 UI）：

| 策略 | 行为 |
|---|---|
| `defensive` | 有攻击意图且格挡不够时优先出格挡牌 |
| `greedy` | 优先出攻击牌，能量花光 |
| `random` | 随机出一张可打出的牌（下限探针） |

## 当前数据（初始生命 78，每格 20 局，0 崩溃）

| 模式 | defensive | greedy | random | 说明 |
|---|---|---|---|---|
| classic | 70% | 50% | 30% | 三策略综合 **50%**，落在 35–55% 目标区间 |
| daily | 70% | 50% | 30% | 与 classic 同曲线（只换种子策略） |
| endless | 平均 8.8 层 | 6.8 层 | 5.8 层 | 无尽没有"胜利"终点，用爬到的层数衡量 |

判定标准：classic 综合胜率 35–55%、最弱策略 ≥15%。当前 50% / 30% 达标。

## 调参记录（真实走过的弯路）

| 改动 | 结果 | 结论 |
|---|---|---|
| 初始 70 血 + 敌人基准值 | classic 67–92% | 太软 |
| 一度同时下调到 60 血并大幅增强敌人 | classic 0% | 过调，单变量原则没守住 |
| 中间值 + 78 血 | 50% / 30% | 收敛，采用 |

**经验**：这类卡牌游戏的胜率对"初始生命"极其敏感，一次只动一个问题才能在 20 局×3 策略的样本里看出方向。

## 复跑方法

```powershell
python tools/smoke_headless.py --runs 20 --mode all
python tools/smoke_headless.py --runs 100 --mode classic --policy defensive --json
```

回归线：`--runs 20 --mode all` 必须 `total crashes: 0`；classic 三个策略的综合胜率保持在 35–55%。
