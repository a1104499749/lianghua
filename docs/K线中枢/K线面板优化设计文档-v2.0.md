# K线面板优化设计文档 v2.0

> **指导思想**：`docs/项目目标/项目目标-个人量化到底要什么V1.1.md`  
> **架构基准**：`.trae/rules` 项目边界（严格遵循）  
> **技术栈**：Lightweight Charts v5 + React 18 + FastAPI + SQLite（不脱离当前项目）

---

## 1. 文档定位与阅读指南

### 1.1 为什么需要这份文档？

K线面板是用户与系统交互的中枢。用户通过K线面板：
- 查看价格走势（K线+均线）
- 发现交易机会（因子信号标记）
- 做出交易决策（多周期共振+背离检测）
- 执行交易操作（下单+风控）

这份文档回答五个问题：
1. **功能有哪些** — K线面板应该提供哪些功能？
2. **如何实现** — 技术架构和代码分层
3. **主流行业怎么做** — TradingView/富途/同花顺的做法
4. **当前项目怎么做** — lianghua项目的实现方案
5. **用户视角怎么看** — 用户如何使用K线面板进行量化决策？

### 1.2 文档结构

```
§2. 功能清单 — 用户能看到什么、做什么操作？
§3. 技术架构 — 代码如何分层、数据流如何流转？
§4. 主流行业实践 — 对标TradingView/富途/同花顺
§5. 当前项目实现 — lianghua的具体实现方案
§6. 用户视角 — 用户如何使用K线面板？
§7. 开发路线图 — 分阶段实施计划
```

---

## 2. 功能清单

### 2.1 核心功能（MVP）

| 功能 | 描述 | 优先级 |
|------|------|--------|
| **K线展示** | 显示日线/周线/月线K线，支持缩放、拖拽 | P0 |
| **均线叠加** | MA5/10/20可配置显示，颜色区分 | P0 |
| **十字光标** | 显示当前K线的OHLC数据，Magnet模式吸附 | P0 |
| **因子信号标记** | 在K线上标记因子评分（箭头+文本） | P0 |
| **多周期切换** | 1F/5F/30F/日线/周线切换 | P1 |
| **成交量** | 底部显示成交量柱状图 | P1 |
| **技术指标** | MACD/KDJ/RSI等指标面板（独立区域） | P1 |

### 2.2 高级功能（V1.5）

| 功能 | 描述 | 优先级 |
|------|------|--------|
| **多周期共振检测** | 同时显示1F/5F/30F/日线的因子信号 | P1 |
| **背离检测** | 价格与MACD/RSI的背离标记 | P1 |
| **信息地雷** | 在K线上标记重要事件（财报/公告/新闻） | P2 |
| **品种叠加** | 同屏显示两只股票（如沪深300+上证指数） | P2 |
| **画线工具** | 趋势线/支撑阻力线/斐波那契回调 | P2 |

### 2.3 用户操作流

```
用户打开K线面板
  → 搜索股票（输入代码或名称）
  → 查看K线走势
  → 查看因子信号标记（箭头+评分）
  → 切换多周期（确认共振）
  → 查看背离检测（确认入场点）
  → 查看信息地雷（排除风险事件）
  → 执行交易操作（下单+止损止盈）
```

---

## 3. 技术架构

### 3.1 前端分层架构（严格遵循`.trae/rules/02-frontend-react.md`）

```
frontend/src/domains/market/
├── presentation/ # 展示层（Container组件）
│   └── KLinePanelContainer.tsx       # 容器组件（数据获取+状态管理）
├── application/ # 应用层（Engine模块）
│   └── KLineChartEngine.ts          # 图表引擎（LWC v5 API调用）
├── infrastructure/ # 基础设施层
│   ├── api/                         # API调用（orval生成的hook）
│   └── markets/                     # 市场数据适配器
└── shared/ # 共享层
    └── types/
        └── kline.ts                 # 类型定义（KLineDataPoint等）
```

**关键规则**（来自`.trae/rules/02-frontend-react.md §1`）：
- ✅ 使用Container/Engine分层（已有`market-data`范例）
- ✅ 状态管理：Zustand stores（`useGlobalStore`/`useKLineLayoutStore`/`useKLineDataStore`）
- ❌ **禁止**使用`features/`目录（v1残留，已废弃）
- ❌ **禁止**在Container中直接调用LWC v5 API（必须委托给Engine）

### 3.2 数据流

```
用户操作（切换股票/周期）
  ↓
KLinePanelContainer（Container组件）
  ↓ 调用 orval hook（自动生成）
GET /api/v1/market_data/kline/{code}?period=K_DAY&adjust=FORWARD
  ↓
后端MarketDataApplicationService（应用服务）
  ↓ 调用 MarketDataRepository（仓储）
  ↓ 调用 FutuAPI（三方服务）
  ↓
返回 KLineDataPoint[]（JSON）
  ↓
KLineChartEngine（Engine模块）
  ↓ 调用 Lightweight Charts v5 API
    - chart.createSeries('Candlestick')
    - series.setMarkers([...])  # 因子信号标记
    - chart.subscribeCrosshairMove(...)  # 十字光标
  ↓
渲染K线面板（用户看到的可视化界面）
```

### 3.3 后端架构（严格遵循`.trae/rules/01-backend-python.md`）

```
backend/domains/market/
├── presentation/ # 展示层（API端点）
│   └── api/v1/market_data.py        # FastAPI路由（/api/v1/market_data/...）
├── application/ # 应用层
│   └── services/market_data_service.py  # MarketDataApplicationService
├── domain/ # 领域层
│   ├── entities.py                   # KLineDataPoint（领域实体）
│   └── repositories.py              # MarketDataRepository（仓储接口）
└── infrastructure/ # 基础设施层
    └── external/futu_api.py         # 富途API适配器
```

**关键规则**（来自`.trae/rules/01-backend-python.md §2`）：
- ✅ 使用FastAPI Depends + Protocol（依赖注入）
- ✅ 领域层零硬依赖（TA-Lib优先，pandas fallback）
- ✅ Pydantic v2（严格模式）
- ❌ **禁止**使用`backend/web/api/`（v1单层，已废弃）

---

## 4. 主流行业实践

### 4.1 TradingView

| 功能 | 实现方式 | 用户体验 |
|------|----------|----------|
| **K线展示** | Canvas渲染（高性能） | 流畅缩放/拖拽 |
| **十字光标** | Magnet模式（吸附到K线） | 精确查看OHLC |
| **指标叠加** | 独立面板（可拖拽调整高度） | 灵活布局 |
| **画线工具** | SVG覆盖层 | 丰富绘图功能 |
| **社交功能** | 想法发布+评论 | 社区互动 |

**对标点**：
- ✅ 十字光标Magnet模式（lianghua已实现）
- ✅ 指标独立面板（lianghua计划实现）
- ❌ 社交功能（lianghua不需要）

### 4.2 富途牛牛

| 功能 | 实现方式 | 用户体验 |
|------|----------|----------|
| **多周期同列** | 同一界面显示多个周期 | 快速对比 |
| **品种叠加** | 叠加指数/行业板块 | 相对强弱分析 |
| **信息地雷** | 在K线上标记财报/公告 | 事件驱动交易 |
| **资金流向** | 实时资金流向面板 | 大单追踪 |

**对标点**：
- ✅ 多周期切换（lianghua已实现）
- 🔄 多周期同列（lianghua V1.5计划）
- 🔄 信息地雷（lianghua V1.5计划）

### 4.3 同花顺

| 功能 | 实现方式 | 用户体验 |
|------|----------|----------|
| **信息地雷** | 在K线上标记新闻/公告/研报 | 事件驱动交易 |
| **问财搜索** | 自然语言查询股票 | 降低使用门槛 |
| **智能选股** | 基于因子评分筛选股票 | 量化选股 |

**对标点**：
- 🔄 信息地雷（lianghua V1.5计划）
- ✅ 因子评分（lianghua已实现，29个因子）

---

## 5. 当前项目实现

### 5.1 现状（v1.3.1）

**✅ 已实现**：
- K线展示（Lightweight Charts v5）
- 均线叠加（MA5/10/20）
- 十字光标（Magnet模式）
- 多周期切换（1F/5F/30F/日线）
- 因子信号标记（箭头+文本，使用`createSeriesMarkers`）

**❌ 存在问题**（来自辩论验证）：
1. `KLineChart.tsx`有1058行，违反单一职责原则
2. 缺少Container/Engine分层（应参考`market-data`范例）
3. 因子评分规则分散在多个地方，应该统一
4. 缺少"用户如何在K线面板上看到因子信号"的清晰说明

### 5.2 重构方案（v2.0）

#### 5.2.1 前端重构

**步骤1：创建Container组件**
```tsx
// frontend/src/domains/market/presentation/KLinePanelContainer.tsx
export const KLinePanelContainer: React.FC = () => {
  const { currentStock } = useGlobalStore();
  const { period } = useKLineLayoutStore();
  
  // 数据获取（orval hook）
  const { data, isLoading } = useGetKline({ code: currentStock });
  
  // 状态管理（Zustand）
  const setKLineData = useKLineDataStore((s) => s.setKLineData);
  
  // 传递给Engine
  return <KLineChartEngine data={data} period={period} />;
};
```

**步骤2：创建Engine模块**
```ts
// frontend/src/domains/market/application/KLineChartEngine.ts
export class KLineChartEngine {
  private chart: IChartApi;
  private candlestickSeries: ISeriesApi<'Candlestick'>;
  
  // 初始化图表
  initChart(container: HTMLDivElement) {
    this.chart = createChart(container, { /* 配置 */ });
    this.candlestickSeries = this.chart.addCandlestickSeries();
  }
  
  // 更新K线数据
  updateData(data: KLineDataPoint[]) {
    this.candlestickSeries.setData(data);
  }
  
  // 标记因子信号
  markFactorSignals(signals: FactorSignal[]) {
    const markers = signals.map(s => ({
      time: s.time,
      position: s.direction === 'buy' ? 'belowBar' : 'aboveBar',
      color: s.direction === 'buy' ? '#26a69a' : '#ef5350',
      text: `评分:${s.score}`,
    }));
    this.candlestickSeries.setMarkers(markers);
  }
}
```

**步骤3：移除旧代码**
- ❌ 删除`features/market/chart/KLineChart.tsx`（1058行，已拆分）
- ❌ 删除`features/market/chart/useKLineChart.ts`（移动到Engine）

#### 5.2.2 后端重构

**步骤1：统一因子评分规则**
```python
# backend/domains/factor/application/factor_scoring_service.py
class FactorScoringService:
    """因子评分服务（统一评分规则）"""
    
    def calculate_score(self, factor_values: dict) -> int:
        """
        计算因子评分（-10 to +10）
        规则：
        - 每个因子值 > 0 → +1分
        - 每个因子值 < 0 → -1分
        - 总和 clamp 到 [-10, +10]
        """
        score = sum(1 if v > 0 else -1 for v in factor_values.values())
        return max(-10, min(10, score))
```

**步骤2：API端点返回因子信号**
```python
# backend/domains/market/presentation/api/v1/market_data.py
@router.get("/api/v1/market_data/kline/{code}/with_factors")
def get_kline_with_factors(
    code: str,
    period: PeriodType = PeriodType.K_DAY,
    adjust: AdjustType = AdjustType.FORWARD,
):
    """返回K线数据 + 因子信号标记"""
    kline_data = market_service.get_kline(code, period, adjust)
    factor_signals = factor_service.get_latest_signals(code, period)
    
    return {
        "code": code,
        "period": period,
        "data": kline_data,
        "factor_signals": factor_signals,  # 新增：因子信号
    }
```

---

## 6. 用户视角

### 6.1 典型使用场景

**场景1：发现交易机会**
```
1. 用户搜索"贵州茅台"(600519)
2. 查看日线K线面板
3. 看到因子信号标记（绿色箭头 + "评分:7"）
4. 切换至30F周期，确认因子信号一致（多周期共振）
5. 查看MACD背离检测（价格新低，MACD未新低 → 底背离）
6. 查看信息地雷（无重大利空事件）
7. 决定买入
```

**场景2：验证因子有效性**
```
1. 用户打开"因子评价面板"
2. 查看各因子的IC/IR值
   - MA5上穿MA20: IC=0.05, IR=0.6 → 有效
   - RSI超买超卖: IC=0.02, IR=0.3 → 无效
3. 决定只使用IC>0.03的因子
4. 返回K线面板，只看到有效因子的信号标记
```

### 6.2 用户常见问题FAQ

| 问题 | 回答 |
|------|------|
| **评分:7是什么意思？** | 因子评分范围-10到+10，7表示强烈买入信号（10个因子中有7个看多） |
| **为什么我的因子评分是-3？** | -3表示看空信号（10个因子中有3个看多、7个看空） |
| **如何判断因子是否有效？** | 查看"因子评价面板"，IC>0.03表示有效，IC>0.05表示优秀 |
| **多周期共振是什么？** | 1F/5F/30F/日线同时显示买入信号，成功率更高 |
| **背离检测如何帮助交易？** | 价格创新低但MACD未创新低（底背离），可能是买入机会 |

---

## 7. 开发路线图

### 7.1 第一阶段（2周）：重构现有功能

**目标**：重构K线面板，符合DDD架构

| 任务 | 描述 | 工作量 |
|------|------|--------|
| 创建Container/Engine分层 | 参考`market-data`范例 | 2天 |
| 统一因子评分规则 | 后端FactorScoringService | 1天 |
| API端点返回因子信号 | `/with_factors`端点 | 1天 |
| 前端显示因子标记 | KLineChartEngine.markFactorSignals() | 2天 |
| 测试+文档 | 单元测试+用户文档 | 2天 |

### 7.2 第二阶段（2周）：添加高级功能

**目标**：实现多周期共振+背离检测

| 任务 | 描述 | 工作量 |
|------|------|--------|
| 多周期共振检测 | 同时显示1F/5F/30F/日线信号 | 3天 |
| 背离检测算法 | 价格与MACD/RSI背离 | 3天 |
| 信息地雷标记 | 财报/公告/新闻标记 | 2天 |
| 用户文档更新 | 使用指南+FAQ | 2天 |

### 7.3 第三阶段（2周）：优化用户体验

**目标**：对标主流行业实践

| 任务 | 描述 | 工作量 |
|------|------|--------|
| 指标独立面板 | MACD/RSI/KDJ可拖拽调整 | 3天 |
| 品种叠加 | 同屏显示两只股票 | 2天 |
| 性能优化 | 大数据量渲染优化 | 2天 |
| 用户测试 | Beta版用户反馈 | 3天 |

---

## 8. 附录

### 8.1 参考文献

1. `docs/项目目标/项目目标-个人量化到底要什么V1.1.md` — 指导思想
2. `.trae/rules/00-project-overview.md` — 项目概览
3. `.trae/rules/01-backend-python.md` — 后端规范
4. `.trae/rules/02-frontend-react.md` — 前端规范
5. `.trae/rules/03-api-design.md` — API设计规范
6. [Lightweight Charts v5文档](https://tradingview.github.io/lightweight-charts/)
7. [TradingView实战案例](https://www.tradingview.com/)

### 8.2 相关文档

- `docs/因子系统/因子系统-项目落地实操指南V2.0.md` — 因子系统文档（姊妹篇）
- `docs/API架构升级/后端DDD重构迁移计划-v2.md` — 后端重构计划
- `docs/K线中枢/K线中枢定位设计文档-v1.0.md` — 缠论中枢设计（未来扩展）

---

**文档版本**：v2.0  
**最后更新**：2026-06-17  
**作者**：lianghua量化分析系统开发组  
**审核**：待定
