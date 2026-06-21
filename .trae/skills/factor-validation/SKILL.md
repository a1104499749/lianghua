---
name: factor-validation
description: 因子系统校准验证。运行 TA-Lib vs fallback 精度测试、检查因子注册完整性、输出因子健康度报告。
---

# 因子校准验证 (factor-validation)

## 描述

因子系统校准验证，确保 49 个 L1 因子的 TA-Lib 主实现和手写 fallback 精度达标，因子注册完整。

**目的**：**严禁** TA-Lib 升级后未校准就上线，**必须** 保证 fallback 精度 < 1e-6。

## 使用场景

- 用户说"验证因子" / "因子校准" / "validate factor"
- 新增/修改因子算法后
- TA-Lib 版本升级后
- 因子相关测试失败时

## 指令

```bash
# 全跑 4 步验证
python .trae/skills/factor-validation/scripts/validate.py

# 只跑某步
python .trae/skills/factor-validation/scripts/validate.py --step 1

# JSON 输出
python .trae/skills/factor-validation/scripts/validate.py --json
```

## 何时触发
- 用户说"验证因子" / "因子校准" / "validate factor"
- 新增/修改因子算法后
- TA-Lib 版本升级后
- 因子相关测试失败时

## 验证流程（4 步）

### Step 1: 运行 TA-Lib 校准测试
```bash
cd backend && python -m pytest tests/test_factor_talib_calibration.py -v --tb=short
```
预期：全部 PASS，TA-Lib 主实现误差 < 1e-10，fallback 误差 < 1e-6（MACD < 1e-5）

### Step 2: 检查因子注册完整性
```bash
# 项目使用 @_register() 装饰器注册因子（不是 def compute_*）
grep -c "^@_register(" backend/domains/factor/services.py
# 检查因子分类分布
grep -E "@_register\(\"[a-z_0-9]+\", FactorCategory\.[A-Z_]+" backend/domains/factor/services.py \
  | sed -E 's/.*FactorCategory\.([A-Z_]+).*/\1/' | sort | uniq -c
```

### Step 3: 检查 TA-Lib 可用性
```bash
python -c "
try:
    import talib
    print(f'TA-Lib available: {talib.__version__ if hasattr(talib, \"__version__\") else \"yes\"}')
    print(f'TA-Lib functions: {len(talib.get_functions())}')
except ImportError:
    print('TA-Lib NOT available — all factors using fallback')
"
```

### Step 4: 因子健康度报告
统计:
- 总因子数
- TA-Lib 主实现因子数（有直接映射的）
- 手写实现因子数（无 TA-Lib 映射的）
- 校准测试通过率

## 输出格式
```
[factor-validation] YYYY-MM-DD 因子健康报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TA-Lib 状态: ✅ 可用 (functions: 158)  / ❌ 不可用（全部用 fallback）
因子总数: 49
  分类分布: TECHNICAL=9 / VOLATILITY=4 / VOLUME=5 / EMA=5 / TREND=5 /
           MEAN_REVERSION=3 / MOMENTUM=4 / BOLL=4 / DIVERGENCE=6 /
           OVERNIGHT=2 / ZHONGSHU=2
校准测试: ✅ 全部通过 (N/N)
  最大 TA-Lib 误差: < 1e-10
  最大 fallback 误差: < 1e-6
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
STATUS: HEALTHY | DEGRADED | BROKEN
```

> **注**:TA-Lib/手写实现的具体数量需要根据 TA-Lib 可用性动态统计,
> 不在此 SKILL.md 中硬编码（避免数字漂移）。
> 统计脚本参考 Step 3 + Step 2 的分类分布。

## 不做什么
- ❌ 不修改因子算法（只验证）
- ❌ 不运行完整回测（由 ci-trigger 负责）
- ❌ 不安装 TA-Lib（如果不可用只报告 WARNING）

## 关联
- 规则引用: 01-backend §因子算法 TA-Lib 优先 / 08-performance §因子计算
- 测试文件: backend/tests/test_factor_talib_calibration.py
- 源码: backend/domains/factor/services.py
