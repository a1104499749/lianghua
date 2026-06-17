import sys

# Read the file
with open(r'I:\Project\lianghua\docs\K线中枢\K线面板优化设计文档-v1.3.1.md', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find appendix B start (line with "## 13. 附录 B")
start_idx = None
for i, line in enumerate(lines):
    if '## 13. 附录 B' in line:
        start_idx = i
        break

if start_idx is None:
    print('ERROR: Could not find appendix B')
    sys.exit(1)

print(f'Found appendix B at line {start_idx + 1}')
print(f'Content: {lines[start_idx].strip()}')

# Find the end of appendix B (next "## 14" or "---" after appendix B)
end_idx = None
for i in range(start_idx + 1, len(lines)):
    if lines[i].startswith('## 14.') or lines[i].strip() == '---':
        end_idx = i
        break

if end_idx is None:
    print('ERROR: Could not find end of appendix B')
    sys.exit(1)

print(f'End of appendix B at line {end_idx + 1}')
print(f'Content: {lines[end_idx].strip()}')

# New appendix B content
new_appendix_b = '''## 13. 附录 B：因子系统完整列表（29 个，对齐 V1.2 实操指南）

> **关键修正**（2026-06-17）：老文档（V1.3）的附录 B 因子分类与实际实现不一致，以下是 **基于 `backend/domains/factor/services.py` 实际代码的 29 因子清单**（7 类）。

### B.1 动量类（4 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 1 | `momentum_5` | 5 日动量 | close | 百分比 | period=5 | 全周期 |
| 2 | `momentum_10` | 10 日动量 | close | 百分比 | period=10 | 全周期 |
| 3 | `momentum_20` | 20 日动量 | close | 百分比 | period=20 | 全周期 |
| 4 | `momentum_60` | 60 日动量 | close | 百分比 | period=60 | 全周期 |

---

### B.2 均值回归类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 5 | `reversion_5` | 5 日反转 | close | 百分比 | period=5 | 全周期 |
| 6 | `reversion_10` | 10 日反转 | close | 百分比 | period=10 | 全周期 |
| 7 | `reversion_20` | 20 日反转 | close | 百分比 | period=20 | 全周期 |

---

### B.3 波动率类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 8 | `volatility_5` | 5 日波动率 | close | 百分比 | period=5 | 全周期 |
| 9 | `volatility_20` | 20 日波动率 | close | 百分比 | period=20 | 全周期 |
| 10 | `volatility_60` | 60 日波动率 | close | 百分比 | period=60 | 全周期 |

---

### B.4 成交量类（3 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 11 | `volume_ratio_5` | 5 日均量比 | volume | 比例 | period=5 | 全周期 |
| 12 | `volume_ratio_20` | 20 日均量比 | volume | 比例 | period=20 | 全周期 |
| 13 | `volume_change` | 成交量变化率 | volume | 百分比 | period=5 | 全周期 |

---

### B.5 趋势类（5 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 14 | `ma_cross_5_20` | 5/20 日均线差 | close | 比例 | fast=5, slow=20 | 全周期 |
| 15 | `ma_cross_10_30` | 10/30 日均线差 | close | 比例 | fast=10, slow=30 | 全周期 |
| 16 | `ma_cross_5_60` | 5/60 日均线差 | close | 比例 | fast=5, slow=60 | 全周期 |
| 17 | `trend_strength` | 趋势强度 (20 日) | close | 比例 | period=20 | 全周期 |
| 18 | `price_ma_ratio` | 现价/MA20 比 | close | 比例 | period=20 | 全周期 |

---

### B.6 隔夜跳空类（2 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 19 | `overnight_gap` | 隔夜跳空 | open, close.shift(1) | 百分比 | - | 全周期 |
| 20 | `intraday_return` | 日内收益率 | open, close | 百分比 | - | 全周期 |

---

### B.7 技术指标类（9 个）

| # | 因子 ID | 中文名 | 输入 | 输出 | 默认参数 | 适用 K 线 |
|---|--------|--------|------|------|---------|---------|
| 21 | `rsi_14` | 14 日 RSI | close | 0~100 | period=14 | 全周期 |
| 22 | `macd_signal` | MACD 信号 | close | 比例 | fast=12, slow=26, signal=9 | 全周期 |
| 23 | `boll_position` | 布林带位置 | close | 0~1 | period=20, nbdev=2 | 全周期 |
| 24 | `atr_14` | 14 日 ATR 占比 | high, low, close | 比例 | period=14 | 全周期 |
| 25 | `k_value` | KDJ-K 值 | high, low, close | 0~100 | fastk=9, slowk=3 | 全周期 |
| 26 | `d_value` | KDJ-D 值 | high, low, close | 0~100 | slowd=3 | 全周期 |
| 27 | `hl_ratio` | 振幅 | high, low, close | 百分比 | - | 全周期 |
| 28 | `close_position` | 收盘价位置 | high, low, close | 0~1 | - | 全周期 |
| 29 | `amount_ratio_5` | 5 日均成交额比 | close, volume | 比例 | period=5 | 全周期 |

**因子总数：29 个**（7 类）

---

### B.8 因子 ID 映射（老文档 → 实际实现）

| 老文档因子 ID | 实际实现因子 ID | 说明 |
|---------------|-------------------|------|
| `MA5` | `ma_cross_5_20` | 老文档是单一 MA，实际是 MA 差 |
| `RSI_14` | `rsi_14` | ✅ 一致 |
| `MACD_DIF` | `macd_signal` | 老文档是 DIF/DEA，实际是 histogram/close |
| `VOL_RATIO_5` | `volume_ratio_5` | ✅ 一致 |
| `ATR_14` | `atr_14` | ✅ 一致 |

---

**参考文档**：
- [因子系统-项目落地实操指南V1.2.md](../因子系统/因子系统-项目落地实操指南V1.2.md) — 29 因子完整定义 + 消费方式 + 数据库存储/读取

---

'''

# Replace appendix B
new_lines = lines[:start_idx] + [new_appendix_b] + lines[end_idx:]

# Write back
with open(r'I:\Project\lianghua\docs\K线中枢\K线面板优化设计文档-v1.3.1.md', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print('✅ Appendix B updated successfully')
print(f'Total lines: {len(new_lines)}')
