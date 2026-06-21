# 因子计算功能异常排查报告（RFC-0004 配套）

> **排查日期**：2026-06-21
> **报告人**：AI（基于 git log + 源码静态分析）
> **关联 RFC**：RFC-0003（K 线分级加载）、RFC-0002（额度预检）
> **结论先行**：**因子计算服务本身正常**，**触发链断裂**——v3.6 新增的异步计算链路只有"接收端"（WS 监听 + 进度条），**没有"发送端"**（没有任何 UI 触发 submitFactorCalc）。

---

## 1. 排查过程（5 步标准）

### 步骤 1：回忆历史对话 + 查 git log

**关键提交**（按时间倒序）：

| commit | 时间 | 关键变更 |
|---|---|---|
| `56164e8` v3.6 严格DDD重构 | 2026-06-21 16:20 | **新增** async_service.py、result_repository.py、useFactorCalcWs.ts |
| `95c5a47` 多模块整理 | 2026-06-21 | 前后端依赖对齐 |
| `dee8023` v2.7 DDD 迁移 | 2026-06-20 | scoring.py / services.py 大改 |
| `0b259cc` 前端 DDD v3 迁移 | 2026-06-19 | factor services 重构 |

**v3.6 commit（56164e8）因子相关变更**：

```diff
+ backend/applications/factor/async_service.py            (NEW, 327 行)
+ backend/infrastructure/factor/result_repository.py      (NEW, 397 行)
+ backend/presentation/api/v1/factors.py                  (+118 行: calc-async, progress, active-tasks, results)
+ backend/domains/factor/scoring.py                       (+32 行: 窗口模式优化)
+ backend/domains/factor/services.py                      (+7 行)
+ frontend/src/shared/hooks/useFactorCalcWs.ts            (NEW, 135 行)
~ frontend/src/app/layout/StatusBar.tsx                   (重构, 引入 WS 订阅)
~ frontend/src/domains/market-data/components/KLineChartArea.tsx  (-13 行, 引入 enableFactorScore={false})
```

### 步骤 2：检查因子计算核心文件

| 文件 | 行数 | 状态 | 备注 |
|---|---|---|---|
| `backend/domains/factor/services.py` | 897 | ✅ 完整 | 48 个因子注册到 `FACTOR_REGISTRY` |
| `backend/domains/factor/evaluation.py` | 88 | ✅ 完整 | IC/IR/分层回测/衰减分析 |
| `backend/domains/factor/scoring.py` | 248 | ✅ 完整 | 因子评分服务 |
| `backend/domains/factor/correlation.py` | ~200 | ✅ 完整 | 因子相关性分析 |
| `backend/applications/factor/async_service.py` | 344 | ✅ 完整 | **新增**异步任务调度 |
| `backend/applications/factor/services.py` | 156 | ✅ 完整 | 同步评价 + LLM 命名 |
| `backend/infrastructure/factor/result_repository.py` | 397 | ✅ 完整 | 因子结果持久化（SQLite） |
| `backend/presentation/api/v1/factors.py` | 275 | ✅ 完整 | 8 个端点（含新增的 calc-async） |

**后端因子计算能力 = 完整无缺**。

### 步骤 3：定位具体变更点（diff 分析）

v3.6 commit 在 **因子触发链** 上做了大手术：

| 链路环节 | v3.6 前 | v3.6 后 |
|---|---|---|
| K线 API 触发因子 | ✅ 是（`get_kline_with_factors` 同步混合） | ❌ 否（解耦） |
| 因子 API 触发 | `POST /factor/evaluate`（同步） | `POST /factor/calc-async`（异步） |
| 进度推送 | 无 | WebSocket `factor_calc_progress` |
| 进度接收 | 无 | `useFactorCalcWs` hook |
| 结果读取 | 无 | `GET /factor/results` |
| 结果持久化 | 无 | `SQLiteFactorResultRepository` |

**触发链对比**（v3.6 目标）：

```
切股票 → 显式 POST /factor/calc-async → 后台异步算因子 → 写 factor_results 表
                                                            ↓
                              WebSocket factor_calc_progress 推送进度
                                                            ↓
                            useFactorCalcWs 接收 → 更新 systemProgress
                                                            ↓
                                       signal/score 读 /factor/results 复用
```

**但前端实际只接入了"接收端"**：

```ts
// frontend/src/app/layout/StatusBar.tsx:27
useFactorCalcWs();  // ✅ 接收 WS 事件
```

**前端"发送端" = 缺失**：

```bash
$ rg "submitFactorCalc" frontend/src --files-with-matches
frontend/src/infrastructure/api/generated/lianghuaQuantAPI.ts   # orval 自动生成（未使用）
frontend/src/shared/hooks/useFactorCalcWs.ts                    # 函数定义
# 没有其他文件调用
```

**两个 React Query Mutation 也没被任何 UI 触发**：

```bash
$ rg "useFactorEvaluate|useFactorFullEvaluation" frontend/src
frontend/src/domains/factor/hooks/useFactor.ts:32   # 函数定义
frontend/src/domains/factor/hooks/index.ts:9-10     # 导出
# 仅定义，无任何 import
```

### 步骤 4：分析变更目的 + 副作用

#### 4.1 变更目的（合理）

v3.6 的设计动机是**解耦 K线展示和因子计算**：

- **老问题**：`get_kline_with_factors` 同步算因子，K线返回延迟 5-10s
- **新方案**：K线立即返回（≤200ms），因子后台算 + WS 进度

设计合理，**问题在落地不完整**。

#### 4.2 副作用（致命）

| 副作用 | 影响 |
|---|---|
| **没有任何 UI 触发 submitFactorCalc** | 用户切股票/打开因子页，**因子永远不会被计算** |
| **StatusBar WS 监听无事件源** | `factor_calc_progress` 永远不推送，监听器形同虚设 |
| **KLineChartArea 显式 disable 因子 markers** | `enableFactorScore={false}`（KLineChartArea.tsx:157） |
| **factor FeatureContent 只用 useFactorList** | 只显示因子库列表，无任何"计算"按钮 |
| **保留旧 `/kline/with_factors` 端点** | 但 KLineChartContainer 不再调用（v3.6 解耦后） |
| **useFactorEvaluate / useFactorFullEvaluation 孤儿** | 定义了但无调用方 |

#### 4.3 触发链断裂图

```
[用户切股票]  ─→  useKLineQuery  ─→  /market-data/kline  ─→  ✅ K线显示
                              │
                              └─  (本应触发) submitFactorCalc  ─→  /factor/calc-async
                                                                        │
                                                                        ↓
                                                                   (实际) ❌ 无调用方
                                                                        │
                                                                        ↓
                                                                   WS factor_calc_progress
                                                                        │
                                                                        ↓
                                                            useFactorCalcWs 收到事件
                                                                        │
                                                                        ↓
                                                            ✅ 更新 systemProgress 进度条
```

**结论**：从"用户切股票"到"更新进度条"中间，**`submitFactorCalc` 这一步没人调用**。

### 步骤 5：问题定位报告

#### 5.1 受影响代码模块

| 模块 | 文件 | 问题 |
|---|---|---|
| **核心缺陷** | `frontend/src/domains/market-data/components/KLineChartArea.tsx:157` | `enableFactorScore={false}` 直接关掉因子 markers |
| **核心缺陷** | `frontend/src/shared/hooks/useFactorCalcWs.ts` | `submitFactorCalc` 函数定义后**无任何 UI 调用** |
| **功能缺失** | `frontend/src/domains/factor/components/FeatureContent.tsx` | 只有因子列表 + LLM 命名，无"计算"按钮 |
| **功能缺失** | `frontend/src/domains/strategy/hooks/useMultiTFFactorScore.ts` | 共振检测用，但没有调度计算 |
| **孤儿代码** | `frontend/src/domains/factor/hooks/useFactor.ts` | `useFactorEvaluate` / `useFactorFullEvaluation` 无 import |
| **孤儿代码** | `backend/applications/market_data/services.py:55` | `get_kline_with_factors` 仍存在但前端未调用 |

#### 5.2 具体变更内容

**v3.6 新增**（已完成）：
```diff
+ backend/applications/factor/async_service.py          # 异步任务编排
+ backend/infrastructure/factor/result_repository.py    # 结果持久化
+ backend/presentation/api/v1/factors.py                # +/calc-async /progress /active-tasks /results
+ frontend/src/shared/hooks/useFactorCalcWs.ts          # WS 订阅 + submitFactorCalc 函数
~ frontend/src/app/layout/StatusBar.tsx                 # 接入 useFactorCalcWs
```

**v3.6 应做但未做**：
```diff
- frontend/src/domains/market-data/components/KLineChartArea.tsx
  应增加: useEffect(() => { submitFactorCalc(symbol, period) }, [symbol, period])
  实际: enableFactorScore={false}  ← 反向

- frontend/src/domains/factor/components/FeatureContent.tsx
  应增加: "批量计算" / "重算" 按钮 + useFactorEvaluate 调用
  实际: 只有 + 新建因子 / 批量回测 / 导出因子组合 / 因子相关性矩阵 4 个空按钮

- frontend/src/domains/strategy/hooks/useMultiTFFactorScore.ts
  应增加: 切股票时触发多周期因子计算
  实际: 仅消费 /signal/score 端点（不依赖 factor_async）

- 清理: backend/applications/market_data/services.py:55-90
  实际: get_kline_with_factors 仍保留（旧 API 未清理）
```

#### 5.3 问题原因分析

**根因**：v3.6 重构时**完成了"接收端"（WS hook + StatusBar 进度条），但遗漏了"发送端"（UI 触发器）**。

| 现象 | 根因 |
|---|---|
| 状态栏看不到"计算中"提示 | 没人调 `submitFactorCalc`，WS 无事件可推 |
| K 线图无因子 markers | `enableFactorScore={false}` 显式禁用 |
| 因子页面只有列表 | FeatureContent 无计算按钮 |
| `signal/score` 不依赖新基础设施 | 老 signal 域走自己的路径（同步算 score） |

#### 5.4 修复建议（按优先级）

| P | 修复 | 工作量 | 触发时机 |
|---|---|---|---|
| **P0** | KLineChartArea 启用 `enableFactorScore={true}` + useEffect 调 `submitFactorCalc` | 5 行 | 切股票/切周期 |
| **P0** | useFactorCalcWs 监听器在 StatusBar 改为在 App 根挂载（已做 ✅），确保 WS 订阅全局唯一 | 0 行（已正确） | 应用启动 |
| **P1** | FeatureContent 加"批量计算选中因子"按钮 + `useFactorEvaluate` | 30 行 | 用户主动 |
| **P1** | useFactorEvaluate / useFactorFullEvaluation 加单元测试 | 50 行 | — |
| **P2** | 删除 `MarketDataApplicationService.get_kline_with_factors`（v3.7 清理） | -30 行 | — |
| **P2** | 评估页/回测页接入因子计算（自动算 + 缓存读） | 100 行 | 切股票 |
| **P3** | 因子增量更新（WebSocket push 新因子值） | 200 行 | 后端新因子 |

#### 5.5 P0 修复代码（最小可用）

```tsx
// frontend/src/domains/market-data/components/KLineChartArea.tsx
import { submitFactorCalc } from '@shared/hooks/useFactorCalcWs';

export const KLineChartArea: React.FC<KLineChartAreaProps> = ({ symbol, ... }) => {
  const effectiveSymbol = symbol ?? storeSymbol;

  // ✅ 修复 v3.6 触发链断裂：切股票/切周期时触发因子计算
  useEffect(() => {
    if (!effectiveSymbol) return;
    void submitFactorCalc(effectiveSymbol, period, undefined, false);
  }, [effectiveSymbol, period]);

  // ... 后续 useTieredKLineFetch 等
};

// 启用因子 markers
<KLineChartContainer
  ...
  enableFactorScore={true}  // ← 改 false → true
/>
```

#### 5.6 验证步骤

修复后预期效果：

1. **应用启动** → StatusBar WS 订阅生效（`useFactorCalcWs` 已挂载）
2. **切股票** → `submitFactorCalc` 触发 → 状态栏出现"计算因子 1/48"进度
3. **3-5 秒后** → 进度到 100% → K 线图因子 markers 渲染
4. **切同一股票到不同周期** → 自动重算（force=false 跳过已算）
5. **控制台日志**：
   ```
   POST /api/v1/factor/calc-async → 200 task_id=...
   WS: factor_calc_progress status=running progress=0.02
   ...
   WS: factor_calc_progress status=done progress=1.0
   GET /api/v1/factor/results → 200 rows=...
   ```

---

## 2. 总结

| 维度 | 状态 |
|---|---|
| 因子计算核心算法 | ✅ 完整（48 因子 + IC/IR/分层/衰减） |
| 后端异步基础设施 | ✅ 完整（async_service + result_repository + 4 端点） |
| 前端 WS 接收 | ✅ 完整（useFactorCalcWs + StatusBar 进度） |
| **前端触发链** | ❌ **断裂（无 UI 调用 submitFactorCalc）** |
| **K线 markers 启用** | ❌ **显式禁用（enableFactorScore={false}）** |
| 因子页面功能 | ⚠️ 半成品（只有列表 + LLM 命名，无计算） |
| 评估/回测页接入 | ❌ 未接入 |

**修复 P0 即可恢复基本功能**（5 行代码），无需触动后端。
