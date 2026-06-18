# .trae 完整性检查与调整建议 — v1.0

> 日期:2026-06-18
> 范围:`I:\Project\lianghua\.trae` (10 rules + 7 skills)
> 参考:[Trae Rules](https://docs.trae.cn/ide_rules) · [Trae Skills](https://docs.trae.cn/ide_skills)
> 项目方向:DDD + Python FastAPI + React TypeScript(单租户本地化)
> 原则:服务 DDD 项目开发优先;发现问题直接改,不考虑向后兼容

---



# 升级完成 ✅-总结
按架构师评估报告,平铺结构保持(未嵌套),完成 11 项修复:

P0 必修(3 项,2h)
#	问题	修复	验证
P0-1a	WatchlistPanel.tsx 有 fetch() 违规	改成 getSnapshotApiV1MarketDataSnapshotGet(orval hook)	npx tsc --noEmit 0 错误
P0-1b	arch-audit 2 处假阳性	scan.py 第 211 行正则容错化 + 排除 // 注释	9/11 → 11/11 PASS
P0-2	factor-validation §Step 2 命令错	改 def compute_ → @_register	grep -c → 49
P0-3a	consistency-check 无 scripts/	新增 324 行 stdlib 脚本(4 类检查)	跑出 2 个真实代码问题
P0-3b	gitignore-check 无 scripts/	新增 208 行 stdlib 脚本(4 类检查)	PASS
P1 小修(4 项,10min)
04-git-workflow frontmatter 加 alwaysApply: false ✓
00-project-overview monitor 行(已存在,无需改 — 我评估报告误判)✓
02-frontend react-router-dom 版本 ^6.28.0 ✓
03-api-contract 删 backend/web/api/(已废除路径)行 ✓
P2 顺手(2 项,3min)
02-frontend orval 8.x 锁定原因 ✓
09-rule-evolution T5 显式列 00 ✓
🎁 意外发现 — consistency-check 跑出的真实代码问题
这些不在本次升级范围(本次只升级 .trae 自身),但报告在 SKILL.md 输出格式中供后续 Phase 修复:

KLineType 前端缺 K_QUARTER/K_YEAR — 后端支持,前端 KLinePeriod 联合类型未暴露
signal 域 9 个端点后端有,前端 orval generated 无 — 可能是 OpenAPI tag 不全
2 个模板字符串差异(orval 用 ${code} vs 后端 {code} — orval 自身机制,正常)
目录结构决策:保持平铺。10 个 rule(00-09)+ 7 个 skill 不嵌套。理由:① 官方"≤3 层嵌套"是上限不是推荐;② 09-rule-evolution 的 T1-T8 引用的是平铺文件名;③ 严禁清单"唯一声明处"语义依赖平铺心智模型。







## 一、整体健康度评分

| 维度 | 评分 | 说明 |
|---|---|---|
| **结构完整性** | ⭐⭐⭐⭐⭐ | 10 rule + 7 skill 全部就位,目录清晰 |
| **官方 frontmatter 规范** | ⭐⭐⭐⭐ | 全部 frontmatter 正确,1 个微瑕(04 scene 字段位置) |
| **内容质量** | ⭐⭐⭐⭐ | 严禁清单集中、单一职责、目录结构清晰 |
| **与现实代码一致性** | ⭐⭐⭐ | **arch-audit 跑出 2/11 FAIL,部分数字硬编码** |
| **技能可执行性** | ⭐⭐ | **4/7 技能只有 SKILL.md,无 scripts/(与官方 best practice 不符)** |
| **综合** | **⭐⭐⭐⭐ 8/10** | **整体非常扎实,但有 3 个 P0 必修项** |

**结论**:`.trae` 已经从"v1/v2 迁移包袱"重生为一份干净的"现状即规范"的标准。**必须修 3 个 P0 才能交付给 DDD 项目使用**。

---

## 二、必须修复的 P0 问题(3 个)

### P0-1:arch-audit 跑出 2/11 FAIL — 规则与代码脱节

**问题**:`python .trae/skills/arch-audit/scripts/scan.py` 实际输出 `PASS: 9/11  FAIL: 2/11`:

| # | 约束 | 状态 | 真实原因 |
|---|---|---|---|
| 7 | orval 单一真相源 | ❌ FAIL | `domains/market-data/components/WatchlistPanel.tsx:87` 有 `fetch()` 调用 |
| 10 | TS strict 全开 | ❌ FAIL | 扫描脚本的正则 `"strict": true` 因 `.replace(" ", "")` 没考虑换行/多空格而**假阳性** |

**修复方案**:

**P0-1a(必须改代码)**:`WatchlistPanel.tsx:87` 那个 `fetch()` 是真违规。
- 查清它调用的是哪个 endpoint
- 走 `apiClient.ts`(统一拦截器/解包)
- 若 generated 还没生成,先放行后端 schema,然后 `pnpm run orval` 生成 hook

**P0-1b(必须改脚本)**:`.trae/skills/arch-audit/scripts/scan.py:211` 的检测逻辑太脆:
```python
ts_strict = '"strict": true' in txt.replace(" ", "")
```
实际 `frontend/tsconfig.json` 是 `"strict": true,` 中间有空格+换行,正则要改成容错版本:
```python
ts_strict = bool(re.search(r'"strict"\s*:\s*true', txt))
```

**影响**:不修就违背"规则自己不能跑红"的承诺,后续 CI 不可信。

---

### P0-2:factor-validation 数字漂移(49 vs 49,刚好,但内部表达不严谨)

**问题**:`SKILL.md` 写"49 个 L1 因子",`Step 2` 让用户跑 `grep -c "def compute_"` — 但实际代码用的是 `@_register()` 装饰器,**`def compute_` 在 services.py 中是 0 个**。

```bash
$ grep -c "^@_register(" backend/domains/factor/services.py
49    # ✅ 实际 49 个,刚好对
$ grep -c "def compute_" backend/domains/factor/services.py
0     # ❌ skill 写的命令会误导
```

**修复方案**:在 `factor-validation/SKILL.md` §Step 2 改命令:
```bash
# 旧(错的)
grep -c "def compute_" backend/domains/factor/services.py
# 新
grep -c "^@_register(" backend/domains/factor/services.py
```

**影响**:不修就跑出 0 hits,用户以为因子系统崩了。

---

### P0-3:4 个 skill 缺 `scripts/` 目录 — 与官方 best practice 不符

**问题**:7 个 skill 中,**只有 3 个(arch-audit / ci-trigger / openapi-sync)有 scripts/**。另 4 个只有 SKILL.md:

| skill | 状态 | 是否需要补 scripts |
|---|---|---|
| `code-review` | ❌ 只有 SKILL.md | **需要**(6 大类检查除依赖注入、风险跨界可写 grep 外,类型对齐等需要脚本) |
| `consistency-check` | ❌ 只有 SKILL.md | **强烈需要**(对比 4 处文件纯靠 grep 太脆) |
| `factor-validation` | ❌ 只有 SKILL.md | **需要**(输出健康度报告需要结构化) |
| `gitignore-check` | ❌ 只有 SKILL.md | **需要**(5 类检查可脚本化) |

**官方依据**:
> 技能的结构: `SKILL.md`(必须) + `examples/` `templates/` `resources/`(可选)
> 在 `{skill_name}` 文件夹下手动添加所需的脚本等资源

**修复方案**:参照 `arch-audit/scripts/scan.py` 的"stdlib only / 零依赖"范式给每个 skill 补一个 `scripts/check.py`,SKILL.md 中"何时触发"块新增 "**自动调用:`python .trae/skills/{x}/scripts/check.py`**"。

**优先级排序**:`consistency-check` > `gitignore-check` > `factor-validation` > `code-review`(前两个纯机械检查,最值得脚本化)

---

## 三、应当修复的 P1 问题(4 个)

### P1-1:`04-git-workflow.md` 的 `scene: git_message` 字段位置异常

**当前**:
```markdown
---
scene: git_message
---
```
**官方规范**(docs.trae.cn/ide_rules):
```markdown
---
scene: git_message   # 与 alwaysApply/globs/description 兼容并存
---
```

**官方原文**:`scene` 字段与 alwaysApply、description、globs 等现有字段**兼容**。建议把 04 改成标准结构,显式声明 alwaysApply:false + scene:git_message 同时存在,避免未来工具读取误判:
```yaml
---
alwaysApply: false
scene: git_message
---
```

### P1-2:00 §前后端领域映射表 缺 `monitor` 行

**当前**:
```
| strategy | strategy | 1:1 |
| backtest | backtest | 1:1 |
| portfolio | portfolio | 1:1 |
| report | report | 1:1 |
| risk | risk | 1:1 |
```
**实际**:`frontend/src/domains/` 里有 `monitor`,对应后端 `alert`,但表格漏写这一行。

**修复**:`00-project-overview.md` 前端领域映射表里加回 `| monitor | alert | UX 命名差异 |`(原大纲里有,执行时漏了)。

### P1-3:02-frontend §1 缺 `react-router-dom` 字段

**02-frontend 表格** 列了 react / react-dom 但没单独列 `react-router-dom`。
**实际**:`frontend/package.json` 是 `react-router-dom: ^6.28.0`(v6 + v7 future flag),与表中"启用 v7 future flag"暗示对应,但**版本字段缺失**会让用户误以为是 v7 旧版本。
**修复**:在表里加一行:
```
| react-router-dom | ^6.28.0 | v6 + 启用 v7 future flag |
```

### P1-4:01-backend §目录布局 + 03-api-contract §功能映射 — 8 大功能 vs 10 router 数量错位

**01-backend §目录布局**:
```
├── presentation/api/v1/   # 运行 ls 查看 router 列表 + deps.py
```
**实际**:`ls backend/presentation/api/v1/*.py` = **11 个**(alerts/backtests/factors/market_data/meta/portfolio/reports/risks/signals/strategies + api_utils)。

**03-api-contract §功能 → 领域映射**:列了 10 个入口 service(`KLineMarkerApplicationService` 等),但 §"严禁清单"中写 `❌ 端点放在 backend/web/api/(已废除路径)` — 这是 v1 残留信息,与"无 v1/v2 包袱"的设计原则冲突。

**修复**:
- 01-backend §目录布局的"运行 ls 查看" 改成更明确表述:router 数量由后端子领域数决定
- 03-api-contract §严禁清单删除 `❌ 端点放在 backend/web/api/(已废除路径)` 一行(00 全局严禁清单已隐含,且 03 自身只关心契约)

---

## 四、可选优化的 P2 问题(2 个)

### P2-1:`02-frontend` 仍提到 `orval 7.x`(过时风险)

**当前**:02-frontend §1 表注:「禁止降级 Vite 到 5.x、升级 orval 到 8.x、在 package.json#pnpm 加 overrides」
**实际**:orval 当前 7.10.0 锁版 ✓,但表注中"禁止升级到 8.x"未注明原因。建议加一句:
> "8.x 的 zod 4 schema 兼容性与项目 Pydantic v2 实体未验证,待官方适配"

### P2-2:09-rule-evolution §受影响 rule 速查表没把 `00` 列出来

**当前 T5(架构文档定稿)**:
> 全部 10 个 rule(路径引用可能变)
**但**:`00-project-overview.md` 自己也是 rule,应当显式列出 T5 → 包含 `00`(因为项目总览会引用 docs 路径)。
修复:把"全部 10 个 rule"改成 `00 / 01 / 02 / 03 / 04 / 05 / 06 / 07 / 08 / 09`,或注明"00 也可能变"。

---

## 五、官方规范差异对照(已对齐,无需改)

| 官方规范 | 当前实现 | 评价 |
|---|---|---|
| frontmatter 字段(alwaysApply/globs/description/scene) | 全部使用正确 | ✅ 优秀 |
| globs 用相对项目根 | `backend/**/*.py` ✓ / `frontend/src/**/*.{ts,tsx}` ✓ | ✅ 优秀 |
| 规则 ≤3 层嵌套 | 当前所有规则平铺在 `.trae/rules/` 根 | ✅ 符合(无需嵌套) |
| 严禁事项不要散落 | 全部在 00,子规则只"引用" | ✅ 符合(执行彻底) |
| 单一职责 | 每文件一领域 | ✅ 符合 |
| SKILL.md 必备 frontmatter(name + description) | 7/7 都有 | ✅ 符合 |
| 技能可选 scripts/templates/examples | 3/7 用了 scripts | ⚠️ 见 P0-3 |
| 全局技能 vs 项目技能 | 全部放项目,正确 | ✅ 符合 |
| 多层嵌套规则 | 当前未用 | ✅ 符合(可选) |

---

## 六、是否需要重组目录?

**官方推荐**的"按域分目录"结构:
```
.trae/rules/
├── general-rules.md
├── backend/
│   ├── api-design.md
│   └── error-handling.md
└── frontend/
    ├── react-best-practices.md
    └── css-naming.md
```

**我的建议**:**当前平铺结构更优**,理由:
1. 10 个规则还在"可一眼看完"的范围(官方说规则多才嵌套)
2. 数字编号 `00-09` 已建立心智模型,改目录会破坏 `09-rule-evolution.md` 中"T1 → 01/02/05"的引用
3. 严禁清单"唯一声明处"是 00,子规则靠引用,目录嵌套会割裂"引用"语义
4. 官方原文:"目前至多支持 3 层嵌套"是上限不是推荐

**结论**:**不动目录结构**。

---

## 七、调整方案汇总(按工作量排序)

| 优先级 | 问题 | 工作量 | 修复方式 |
|---|---|---|---|
| **P0-1a** | WatchlistPanel.tsx 那个 fetch() | 30 min | 改成 `apiClient.post(...)` |
| **P0-1b** | arch-audit 脚本 TS strict 假阳性 | 5 min | 改 scan.py 第 211 行正则 |
| **P0-2** | factor-validation 数字漂移 | 5 min | 改 SKILL.md §Step 2 命令 |
| **P0-3a** | consistency-check 补 scripts/ | 1 h | 写 `check.py`(stdlib only) |
| **P0-3b** | gitignore-check 补 scripts/ | 30 min | 同上 |
| **P1-1** | 04-git-workflow frontmatter 加 alwaysApply:false | 2 min | Edit |
| **P1-2** | 00 §前后端映射补 monitor 行 | 1 min | Edit |
| **P1-3** | 02-frontend 补 react-router-dom 版本行 | 1 min | Edit |
| **P1-4** | 03-api-contract 删过时的"已废除路径"行 | 1 min | Edit |
| P2-1 | 02-frontend 注明 orval 8.x 锁定原因 | 2 min | Edit |
| P2-2 | 09-rule-evolution §T5 显式列 00 | 1 min | Edit |
| **总计 P0+核心** | | **约 2 h** | 改 4 个文件 + 2 个新脚本 |
| **总计含 P1+P2** | | **约 2.5 h** | |

---

## 八、行动建议(分阶段)

### 🚀 第一阶段:修 P0(2 h,必修)
1. **P0-1a** 修 WatchlistPanel fetch
2. **P0-1b** 改 arch-audit scan.py
3. **P0-2** 改 factor-validation SKILL.md
4. **P0-3a** 写 consistency-check scripts/check.py
5. **P0-3b** 写 gitignore-check scripts/check.py
6. 验证:`python .trae/skills/ci-trigger/scripts/run.py` 全过

### 🎯 第二阶段:小修 P1(10 min,顺手做)
1. P1-1 改 04-git-workflow frontmatter
2. P1-2 00 §补 monitor 行
3. P1-3 02-frontend §补 react-router-dom
4. P1-4 03-api-contract §删过时行
5. P2-1 / P2-2 顺手修

### 🔮 第三阶段:可选增强
- `code-review` 补 scripts/(复杂度高,优先级低)
- `factor-validation` 补 scripts/(命令式即可,价值低)
- 评估是否要拆 02-frontend(200 行)成 02-frontend-core + 02-frontend-kline

---

## 九、附加:本项目特有的微调建议

1. **`@scene#18:"Skill 开发"` 引用 3 处不全** — 当前只在 arch-audit / ci-trigger / openapi-sync 的"何时触发"块里出现。建议:
   - 在所有 7 个 skill 的 SKILL.md §何时触发 都加一句
   - 在 09-rule-evolution §相关 rule 速查表 加一行:scene#18 → 7 个 skill 全部

2. **factor 数量已到 49,与 skill 一致** — 但 factor-validation §输出示例写"15 个 TA-Lib + 34 手写",需要核对实际分布:
   ```
   $ grep -c "talib\." backend/domains/factor/services.py  # TA-Lib 调用
   实际:需用脚本统计,SKILL.md 写 15 是历史快照
   ```
   建议:在 health report 里改成"动态统计",不再硬编码"15/34"。

3. **00-project-overview §全局严禁清单 14 条,过多** — 建议拆出到 07-security 集中管理,00 只保留硬约束 5 条 + 严禁事项引用 07。
   (但这违反"严禁事项唯一声明处"原则,**不推荐改**)

---

## 十、最终结论

> **调整必要性**:**必须调整**(P0 三件套)
> **调整规模**:**小** — 改 4 个文件 + 写 2 个 Python 脚本 ≈ 2 小时
> **向后兼容**:**不考虑** — 按用户要求,直接重写
> **质量提升**:**显著** — arch-audit 从 9/11 → 期望 11/11,4 个 skill 从"描述性"升级为"可执行"

`.trae` 整体已经做到了"无历史包袱"的目标(完成性报告 v1.0 写得很到位),但**规则自己跑不过自己**(arch-audit FAIL)是致命硬伤,这是必须修的根因。
