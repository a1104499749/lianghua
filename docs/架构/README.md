# 架构与功能文档索引

本目录是 lianghua 项目的架构与功能文档统一入口，取代历史散落在 `docs/project-*.md` 的多份文档。

## 四大核心文档

| 文档 | 内容 | 适用场景 |
|---|---|---|
| [后端架构.md](./后端架构.md) | 5 层架构 / 8 大领域 / 6 大引擎 / 8 类 Provider / API 设计 / 数据存储 / 核心数据流 | 后端开发、架构决策、跨领域设计 |
| [前端架构.md](./前端架构.md) | 5 层目录 / 8 大领域 / K 线渲染引擎（9 Manager + 19 指标）/ 状态管理 / orval 单一真相源 / 三栏三段式布局 / 骨架屏状态机 / 视觉栈 | 前端开发、UI 重构、性能优化 |
| [功能需求.md](./功能需求.md) | 产品定位 / 功能全景 / 9 大领域功能矩阵 / 数据基础设施层 / 前端核心交互 / 非功能性需求 / 5 个用户场景 / 验收基线 | 需求评审、功能验收、用户场景验证 |
| [未来还需开发的功能.md](./未来还需开发的功能.md) | Phase 3b/4 路线图 / P0-P3 优先级分级 / 技术债务清理 / 风险与应对 / 不做的事情 | 路线规划、技术债务管理、决策参考 |

## 文档关系

```
后端架构.md ←→ 前端架构.md    （前后端 1:1 领域映射）
     ↓              ↓
功能需求.md ←→ 未来还需开发的功能.md  （当前 vs 未来）
```

- **后端架构** 与 **前端架构** 通过 8 大领域 1:1 映射对齐
- **功能需求** 描述当前已实现的功能全景
- **未来还需开发的功能** 描述 Phase 3b/4 路线图与技术债务

## 与 .trae 规则的关系

| .trae 规则 | 引用的架构文档 |
|---|---|
| [00-project-overview.md](../../.trae/rules/00-project-overview.md) | 全部 4 个文档（alwaysApply） |
| [01-backend.md](../../.trae/rules/01-backend.md) | 后端架构.md |
| [02-frontend.md](../../.trae/rules/02-frontend.md) | 前端架构.md |
| [11-data-infrastructure.md](../../.trae/rules/11-data-infrastructure.md) | 后端架构.md（数据基础设施层章节） |

## 历史文档迁移说明

以下历史文档已废弃，内容已迁移到本目录：

| 历史文档 | 迁移到 |
|---|---|
| `docs/project-overview.md` | 本目录 4 个文档 |
| `docs/project-architecture.md` | 后端架构.md + 前端架构.md |
| `docs/project-code-style.md` | .trae/rules/01-backend.md + 02-frontend.md |
| `docs/project-database.md` | 后端架构.md（数据存储章节） |
| `docs/project-frontend.md` | 前端架构.md |
| `docs/project-backend.md` | 后端架构.md |

## 重构方案文档（保留）

以下文档位于 `docs/重构方案/`，是数据基础设施层的设计与执行依据，保留不动：

- `数据基础设施层总体设计方案-v3.0.md`（v4.0）
- `数据基础设施层执行与验收文档-v2.0.md`（v3.0）
- `功能需求与架构演进路线图-v2.0.md`（v3.0）
