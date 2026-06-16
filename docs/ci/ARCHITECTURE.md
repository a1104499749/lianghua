# lianghua - CI/CD 架构设计与决策记录

> 本文记录 CI 搭建的**为什么**，而不只是**做了什么**。
> 每个重大决策都附 ADR（Architecture Decision Record），便于未来回顾。

---

## 1. 目标与约束

### 1.1 用户原始诉求

> 同步 lianghuaV2 的 CI 配置到本仓库，确保环境一致，能在干净环境下从 `requirements.txt` 重建 `.venv`。

提炼为可验证的 4 个目标：

| 编号 | 目标 | 验证方式 |
|---|---|---|
| G1 | 首次 clone → `start.py` 能自动建 `.venv` 并装好依赖 | CI 在干净 venv 状态跑 `start.py --setup` 必须成功 |
| G2 | `.venv` 在不同机器/Runner 上结果一致 | 锁 Python 版本到 3.13、锁依赖到 `requirements.txt`、用 pip cache |
| G3 | 改坏 `start.py` 早期发现 | `py_compile` + import 链 smoke + AST 级别检查 |
| G4 | 改坏 `requirements.txt` 早期发现 | 完整性预检 + 真跑 `pip install -r` 验证 |

### 1.2 项目特殊约束

| 约束 | 来源 | 影响 |
|---|---|---|
| Python 3.13+ | `README.md:26` 声明 | CI Runner 必须装 3.13（start.py 顶部 `_MIN_PY=(3,12)` 是保守值；CI 以 README 为准） |
| `futu-api` Windows-only | 富途官方 | CI 必须在 Windows Runner 上跑 |
| `TA-Lib` 需要 C 库 | 系统依赖 | Windows 用预编译 wheel OK；Linux 需 apt |
| `start.py` 顶层 hard-assert | 设计选择 | Python 版本不一致会立刻崩 |
| 业务代码 DDD 迁移中 | `git status` 显示 backend/presentation/ + domains/ 已就位，旧 modules (core/ web/ strategies/ factors/ risk/ alerts/ research/) 未删 | smoke 阶段需容忍业务代码"部分 import 失败" |
| frontend 位置 | `frontend/` 在项目根，不在 `backend/web/frontend/`（V2 文档已修正） | `frontend_probe.py` 默认 `--frontend-dir frontend` |
| 自托管 GitLab/Gitea | 用户指定 | 不能用 GitHub-hosted Runner |

---

## 2. 决策记录（ADR）

### ADR-001: CI scope covers "start.py + deps + frontend probe", with graceful presentation layer probe

**Status**: Accepted

**Context**:
本仓库处于 V2 DDD 迁移期：
- ✅ 已就位：`backend/presentation/`（v1 router）/`backend/domains/`（7 contexts）/`backend/applications/`/`backend/event_bus/`/`backend/infrastructure/`/`backend/shared/`
- ⏳ 未删：旧 `backend/core/` `backend/web/` `backend/strategies/` `backend/factors/` `backend/risk/` `backend/alerts/` `backend/research/` `backend/detectors/`
- 🆕 `frontend/` 在项目根（非 `backend/web/frontend/`）

旧模块在迁移期 import 会失败是预期。

**Decision**:
CI 验证 5 件事：
1. `start.py` 本身可解析、可 import、Python 版本正确（README 锁 3.13）
2. `requirements.txt` 安装干净、平台敏感包预检
3. `.venv` 自动注入在干净环境工作（`start.py --setup`）
4. `presentation.api.v1` 能 import（V2 迁移成功标志）— **失败不阻塞**，仅 `[INFO]`
5. `frontend/` 存在则校验栈（React 18 / TS 5.5 / Vite 5 / orval 8.17 / Biome 2.5 / pnpm 9+），缺失则优雅跳过

**Does NOT do**:
- ❌ 跑 pytest（业务代码未稳定）
- ❌ 跑 orval（需后端 openapi.json 落盘）
- ❌ 跑 Vite build（业务代码就位后再开）
- ❌ Vulture 死代码扫描
- ❌ mypy 类型检查
- ❌ 任何依赖完整 backend 业务代码的检查

**Consequences**:
- ✅ CI 反馈真实：红灯 = 真的坏了
- ✅ presentation 层探测提供"迁移进度"可见性
- ✅ 当旧模块清空后，smoke 阶段可加严（去掉 `|| Write-Host "[INFO]"`）
- ⚠️ 团队需知"CI 不测业务代码"是设计选择

---

### ADR-002: 自托管 Windows Runner（Linux 排除）

**状态**：Accepted

**上下文**：
`requirements.txt` 含 `futu-api`，富途官方**只发布 Windows wheel**。`TA-Lib` 在 Linux 需要 `apt-get install libta-lib-dev`。

**决策**：
CI 强制使用自托管 Windows Runner（`tags: [windows]` 或 `runs-on: [self-hosted, windows]`）。

**替代方案**：
- "在 Linux Runner 上跳过 futu-api 安装"：等于把"和开发机一致"的核心价值砍掉
- "用 Docker 模拟 Windows"：官方 Docker 镜像 Windows 不是真 Windows，且 Runner 通常是 Linux host
- "分两个 pipeline（Windows 完整 / Linux 核心）"：复杂度 3x+，维护成本高

**后果**：
- ✅ 与开发机（Windows）行为完全一致
- ⚠️ 团队需维护 Windows Runner（基础设施成本，但这是引入 futu-api 的必然代价）

---

### ADR-003: 5 Stage 串行（static → bootstrap → audit → smoke → frontend）

**状态**：Accepted

**上下文**：
- 静态检查：0 网络、0 venv、< 5 秒
- venv 注入（`pip install -r`）：网络下载 ~21 个包、3-5 分钟
- audit / smoke / frontend 都依赖 venv

如果合并到一个 job，开发者改个格式问题要等 5 分钟才能看到反馈。

**决策**：
5 stage 串行 + audit/smoke/frontend 并行：
```
static  (lint:startup)                    < 5s
   ↓
bootstrap (venv:setup)                    < 5min, 核心
   ↓           ↓              ↓
audit        smoke          frontend       < 30s each, 并行
```

**后果**：
- ✅ 快速反馈：lint 失败 5 秒出结果
- ✅ 3 个 venv 阶段并行节省 1-2 分钟
- ⚠️ 需要 Runner 支持并行 job（自托管 Runner 通常支持）

---

### ADR-004: CI 辅助脚本零外部依赖（纯 stdlib）

**状态**：Accepted

**上下文**：
- CI 脚本本身需要稳定，不能"脚本依赖的包升级导致 CI 挂了"
- `pip install` 是 CI 验证的对象，脚本不应反过来依赖 pip

**决策**：
`scripts/ci/*.py` 全部用 Python 标准库实现：
- `check_python_version.py`：仅用 `sys` / `argparse`
- `verify_requirements.py`：仅用 `pathlib` / `collections` / `argparse`
- `smoke_start.py`：仅用 `importlib` / `os` / `sys` / `pathlib`
- `frontend_probe.py`：仅用 `json` / `pathlib` / `argparse`

**后果**：
- ✅ 脚本可在任何 Python 3.10+ 跑，不依赖 venv
- ✅ 脚本升级 = 改 Python 文件，无 lockfile
- ⚠️ 牺牲了便利性，可接受

---

### ADR-005: 平台敏感包不阻塞 CI（仅 WARNING）

**状态**：Accepted

**上下文**：
- `futu-api`：Windows-only
- `TA-Lib`：需系统 C 库
- `pandas-ta 0.3.14b`：cp313 wheel 不全
- `vectorbt` / `quantstats`：依赖链复杂

**决策**：
- 核心包（fastapi/uvicorn/pydantic/pandas/numpy/duckdb/diskcache/loguru/tenacity/dotenv）**必须**能 import，失败 = CI 失败
- 平台敏感包（futu-api/TA-Lib/pandas-ta/vectorbt/quantstats）**允许**失败，但要在日志中明确标注 WARNING

**后果**：
- ✅ 跨 Runner / 跨平台兼容性不被一个包卡死
- ✅ 真实破坏（核心包挂了）依然能挡住
- ⚠️ 需要团队 review WARNING

---

### ADR-006: GitLab CI 主线 + Gitea Actions 备选

**状态**：Accepted

**上下文**：
用户用自托管 GitLab + Gitea。两个 CI 系统语法略有不同。

**决策**：
- `.gitlab-ci.yml`：主流水线，5 stage
- `.gitea-ci/workflow.yaml`：备选，与主线共享 `scripts/ci/*.py`
- 维护原则：**不**在两个文件里复制脚本逻辑，差异仅在 YAML 语法层

**后果**：
- ✅ 团队可按需切换平台
- ⚠️ 维护成本 = 2x（YAML 需手动同步），但脚本逻辑只 1 份

---

### ADR-007: start.py._MIN_PY 故意保留 3.12，CI 锁 3.13

**状态**：Accepted

**上下文**：
- README 顶部声明 `Python 3.13+ (已测试 3.13.12)` — 硬约束
- `start.py._MIN_PY = (3, 12)` — 保守值，让 3.12 用户能装 pandas-ta 的 3.13 wheel
- CI 不应比 README 宽松

**决策**：
- `start.py` 顶部保持 `_MIN_PY = (3, 12)`（不变）
- CI 锁 `3.13`（与 README 一致）
- `smoke_start.py` 中 `_MIN_PY` 不一致时**只 WARN 不 FAIL**（避免设计差异导致红）

**后果**：
- ✅ `start.py` 可在 3.12 跑（让边缘用户能起来）
- ✅ CI 严格守住 README 约束
- ✅ 设计差异被 WARN 显式记录，开发者可见

---

## 3. Job matrix

| Job | Stage | Runner | Network | venv | Failure semantics |
|---|---|---|---|---|---|
| `lint:startup` | static | Windows | ❌ | ❌ | hard fail |
| `venv:setup` | bootstrap | Windows | ✅ | creates | hard fail (G1) |
| `deps:platform-audit` | audit | Windows | ❌ | reuses | core pkg hard fail / sensitive pkg WARN |
| `smoke:startup` | smoke | Windows | ❌ | reuses | hard fail（start.py 链）+ 容忍 presentation 探测失败 |
| `frontend:probe` | frontend | Windows | ❌ | reuses | graceful skip if missing / hard fail if stack mismatches |
| `cleanup:on_success` | smoke | Windows | ❌ | deletes | allow fail |

## 4. Future extension

当业务代码稳定，**追加**（不要改现有 5 job）：

```yaml
# 业务层测试（等 backend/ 落盘完整后追加）
test:unit:
  stage: smoke
  needs: ["venv:setup"]
  tags: [windows]
  script:
    - & $VPY -m pytest tests/ -v --tb=short

# 前端构建（等 frontend/ 栈稳定后追加）
build:frontend:
  stage: frontend
  needs: ["frontend:probe"]
  tags: [windows]
  script:
    - cd frontend
    - pnpm install --frozen-lockfile
    - pnpm run orval    # regenerate React Query hooks
    - pnpm run typecheck
    - pnpm run check     # Biome lint
    - pnpm run build     # Vite build → backend/web/static/react/
```

**DON'T**:
- ❌ Add `|| true` to lint / setup jobs
- ❌ List every README-mentioned check
- ❌ Change `start.py._MIN_PY` without updating 4 处（见下）

---

## 5. 4 处 Python 版本同步点

| 文件 | 位置 | 当前值 |
|---|---|---|
| `start.py` 顶部 | `_MIN_PY = (3, 12)` | (3, 12) 保守 |
| `.gitlab-ci.yml` | `variables.PYTHON_VERSION` | "3.13" |
| `.gitea-ci/workflow.yaml` | `env.PYTHON_VERSION` | "3.13" |
| `scripts/ci/smoke_start.py` | `EXPECTED_MIN_PY` | (3, 13) |
| `scripts/ci/check_python_version.py` 的 CI 调用 | `--min 3.13` | "3.13" |

**改任意一处必须同步改其余 4 处。**

---

## 6. 本地手动验证

```powershell
# 模拟 lint:startup
python -m py_compile start.py
python scripts/ci/check_python_version.py --min 3.13
python scripts/ci/verify_requirements.py --file requirements.txt

# 模拟 venv:setup（如果当前没 venv）
Remove-Item -Recurse -Force .venv
python start.py --setup --no-vite

# 模拟 deps:platform-audit + smoke:startup
.venv\Scripts\python.exe -c "import fastapi, pandas, numpy, duckdb, diskcache"
.venv\Scripts\python.exe scripts/ci\smoke_start.py
.venv\Scripts\python.exe scripts/ci\frontend_probe.py
```

如果以上全部通过，CI 也会通过。
