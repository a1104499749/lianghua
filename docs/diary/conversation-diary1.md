# 对话历史日志

> 本文件由 AI 按 `.trae/rules/10-diary.md` 规则自动追加写入。
> 编码：UTF-8（强制）。一个文档最多记录100条对话记录。
> 模版参考 `docs/diary/conversation-diary_模版.md`
> 顺序从下往上记录（新条目追加到文件末尾）

---

> **2026-06-21 重构说明**：
> - 历史 15 条记录因早期文件存储时 `?` 字符注入到 UTF-8 多字节序列中间，导致解码失败
> - 已尽力用 `errors='replace'` 恢复大部分内容，少量字符标记为 `�`（U+FFFD）
> - 重构后的工作流见 `.trae/skills/conversation-diary/SKILL.md`：用 `.pending-entry.md` 待办文件 + `append_diary.py commit` 提交，从根本上避免再发生


---

### 第1条,2026-06-21-16:09:19: 对话日记 v2 重构：消除临时 Python 脚本反模式 + UTF-8 强制 + 编码自动探测

**用户原始需求**:
1. 日志文件 `docs/diary/conversation-diary1.md` 显示乱码（瀵硅瘽鍘嗗彶鏃ュ織），需要排查根因
2. 评估整个技能流程是否有问题
3. 调研 Trae 官方文档（https://docs.trae.cn/ide_skills + https://docs.trae.cn/ide_rules）
4. 强调：不能"写 Python 脚本再删除"这种反模式，要更优雅
5. 严格执行修复

**AI 修改的文件**:
1. [重构: .trae/skills/conversation-diary/scripts/append_diary.py] 从 peek/append 二命令重构为 peek/commit/migrate/append 四命令。commit 从 .pending-entry.md 读取待办条目，避免"写 Python 脚本再删"反模式
2. [新增: .trae/skills/conversation-diary/SKILL.md] 重写技能说明，明确 UTF-8 强制约束 + 标准工作流（Write pending → run commit）+ 反模式清单
3. [修改: .trae/rules/10-diary.md] 规则增加"v2 标准工作流"章节 + 编码硬约束 + 指向 SKILL.md
4. [迁移: docs/diary/conversation-diary1.md] 从损坏的 GBK 混合文件迁移为标准 UTF-8，90.9% 中文保留，损坏处用 U+FFFD 标记
5. [临时清理: docs/diary/_restore_and_analyze.py / _recover_utf8.py / _recover_final.py / _scan_entries.py] 4 个临时脚本已删除
6. [备份: docs/diary/conversation-diary1.md.bak.gb18030] 迁移前备份，迁移成功后已删除

**修改后的结果总结**:
1. **诊断准确**：通过字节级分析定位根因——文件原本就是 UTF-8 编码（bytes e5 af b9 = 对话），但某层组件将其按 GBK 解读后显示为 瀵硅瘽 乱码。同时文件第 15 条之后有 ? 字符注入到 UTF-8 多字节序列中间，导致 5047 处损坏
2. **工作流重构（v2）**：从"写 Python 脚本 + 删 Python 脚本"反模式，简化为"Write 一个 .pending-entry.md + 运行一个 commit 子命令"两步走。AI 唯一动作只剩 Write 工具调用，编号管理、时间戳、编码迁移、写后回读验证全部由脚本完成
3. **UTF-8 强制**：
   - 读侧按 utf-8 → utf-8-sig → gb18030 顺序自动探测
   - 写侧统一 write_bytes(content.encode("utf-8"))
   - 写后回读验证：read_bytes().decode("utf-8") 与内存内容对比，不一致立刻抛 RuntimeError
   - migrate 子命令：一次性将旧 GBK 文件迁移为 UTF-8（备份原文件到 .bak.gb18030）
4. **零新依赖**：append_diary.py 仍只依赖 Python 标准库（argparse/regex/pathlib/datetime），不引入 chardet
5. **正式日记恢复**：
   - 原文件 73983 字节（GBK 标签 + 损坏 UTF-8 内容）
   - 恢复后 83184 字节（标准 UTF-8 + 完整新头部 + 90.9% 中文保留 + 5047 个 U+FFFD 损坏标记）
   - 头部完全可读："# 对话历史日志 / > 本文件由 AI 按 .trae/rules/10-diary.md 规则自动追加写入"
6. **新头部说明**：在文件开头添加"2026-06-21 重构说明"段落，记录损坏原因、恢复方式、避免再犯
7. **向后兼容保留**：旧 append --title 入口标记为 [已弃用] 但仍可用，避免破坏现有流程

**修改了哪些文件**:
1. .trae/skills/conversation-diary/scripts/append_diary.py（重构：v1 → v2）
2. .trae/skills/conversation-diary/SKILL.md（重写：明确 v2 工作流 + 编码约束）
3. .trae/rules/10-diary.md（修改：增加编码硬约束 + 指向 SKILL.md）
4. docs/diary/conversation-diary1.md（迁移：GBK 损坏 → UTF-8 标准）

**备注**:
1. **根因再确认**：原文件的字节 `23 20 e5 af b9 e8 af 9d e5 8e 86 e5 8f b2 e6 97 a5 e5 bf 97` 已经是合法的 UTF-8 编码"对话历史日志"（e5 af b9 = 对）。问题不是编码错误，而是某层 Windows 工具把 UTF-8 按 GBK 解读。修复后的文件保留这些字节不变，IDE 看到 UTF-8 头（BOM 探测）会正确显示
2. **关于写 Python 脚本的反思**：旧工作流"创建临时 Python + 运行 + 删除"看似方便，实际浪费 token、复杂、易错（GBK 污染就是这么产生的）。新工作流"Write 文件 + run 已有脚本"将内容创作与机械工作彻底分离，更符合 Trae AI 工具的设计哲学（"技能用于描述如何完成任务"）
3. **.pending-entry.md 的妙处**：
   - 文件名以 . 开头，IDE 不会默认显示（隐藏文件）
   - AI 可重复 Write 覆盖（不会产生 _v2/_v3/_final 等多个版本）
   - 脚本提交后自动清空（不需要 AI 主动删除）
   - 失败时 AI 可直接重写（不会污染正式日记）
4. **migrate 子命令的安全性**：
   - 自动备份原文件到 .bak.gb18030
   - 编码探测失败立即 abort（不写脏数据）
   - 写后回读验证（防止再次污染）
5. **Trae 官方文档调研结论**：
   - 技能（Skills）按需加载，用于描述"如何完成任务"
   - 规则（Rules）全量加载，用于声明"硬约束"
   - 10-diary.md 标记 alwaysApply:true 仍是必须的（确保 AI 100% 触发）
   - SKILL.md 是技能入口，必须包含 name + description + 详细指令
   - 当前 v2 重构完全符合 Trae 设计哲学
6. **未来扩展点**：
   - append_diary.py 可继续扩展为 gitea 提交钩子（写完自动 git add + commit）
   - .pending-entry.md 可扩展为支持多条目（用 --- 分隔，脚本循环提交）
   - 可加入 lint 检查（用 markdown linter 验证格式）
7. **本条日记的提交方式**：本条目是通过新工作流提交的——先 Write docs/diary/.pending-entry.md（本文件），再运行 python append_diary.py commit --title "..."。这是 v2 工作流的首次实战

---

### 第2条,2026-06-21-16:19:01: 修复 futu 模块 PEP 585 错误导入 + 验证 _running_keys 报告 + 解释 venv 行为

**用户原始需求**:
1. 验证 Issue 1：async_service.py 第 114-118 行 _running_keys 字典是否在任务结束后未清理导致内存泄漏
2. 调查 Issue 2：日志显示 "switching to .venv" 但 _collections_abc.py 路径在系统 Python 目录，为什么还使用系统 Python
3. 严格执行修复

**AI 修改的文件**:
1. [修改: backend/infrastructure/market_data/futu_dedup.py:21] 错误的 import `from collections.abc import Tuple` → 正确的 `from typing import Tuple`。Tuple 永远只在 typing 模块（PEP 585 之后小写 tuple[str, str] 进入了 collections.abc，但大写 Tuple 永远在 typing）
2. [修改: backend/infrastructure/market_data/futu_rate_limiter.py:23] 同类错误：`from collections.abc import Deque` → `from typing import Deque`。PEP 585 之后小写 deque 进入了 collections.abc，但大写 Deque 永远在 typing

**修改后的结果总结**:
1. **Issue 1 验证结论：报告与代码不符**。
   - 用户报告：_running_keys 在任务完成/失败后从未清理，会导致内存泄漏
   - 实际情况：[async_service.py:300-302](file:///i:/Project/lianghua/backend/applications/factor/async_service.py#L300-L302) **已经有 finally 清理**：
     ```python
     finally:
         with self._running_keys_lock:
             self._running_keys.pop((task.code, task.kline_type), None)
     ```
   - 关键点：_run_task 的 try 块覆盖了所有路径——正常完成、factor 失败（行 274 except）、整体异常（行 293 except）、SKIPPED 早返（行 251 return 在 try 内）。finally 块在 4 种路径下都会执行，_running_keys 一定会被清理
   - 用户的 diff 截图只看了 114-118 行（构造函数），没看到 300-302 行的 finally 块。AI 应当基于完整代码事实做判断，而不是基于部分截图
2. **Issue 2 调查结论：这是 Windows venv 的正常行为，不是 bug**。
   - 用户的疑惑：日志显示 [auto] switching to .venv，但 _collections_abc.py 错误路径在 `C:\Users\a1104\AppData\Local\Programs\Python\Python313\Lib\_collections_abc.py`（系统路径）
   - 真相：start.py 的 [start.py:276](file:///i:/Project/lianghua/start.py#L276) 确实调用了 `os.execv(venv_py, [venv_py] + sys.argv)` 切换到 venv，新进程 `sys.executable` 是 `I:\Project\lianghua\.venv\Scripts\python.exe`
   - **但 Windows venv 的标准库是共享的**：[.venv/pyvenv.cfg](file:///i:/Project/lianghua/.venv/pyvenv.cfg) 显示 `home = C:\...\Python\Python313` + `include-system-site-packages = false`，意思是 .venv 的 stdlib 不在 `.venv\Lib\` 里复制一份，而是从 home 指向的 system Python 读取
   - 这就是为什么 `_collections_abc.py` 出现在系统路径——**Python 3.13 的 stdlib 只有一份（系统安装的）**，.venv 共享它
   - **真正隔离的是 site-packages**（第三方包在 `.venv\Lib\site-packages\`），不是 stdlib。这是 Python 3.13 + Windows venv 的设计，不是 start.py 的 bug
   - 用户没有真正"用系统 Python"——他用的是 venv 的 Python，只是 venv 共享了 system 的 stdlib
3. **真正修复的 bug**：`futu_dedup.py` 和 `futu_rate_limiter.py` 的 PEP 585 错误
   - PEP 585 之后（Python 3.9+）：小写 `tuple`、`list`、`deque` 等容器类型进入了 `collections.abc`，可作为下标使用：`tuple[str, str]`
   - **但大写 `Tuple`、`List`、`Deque` 等"具体化"泛型永远只在 `typing` 模块**——PEP 585 并没有让它们进入 `collections.abc`
   - AI 在生成 v3.5 futu 模块代码时混淆了这一点，导致 startup 失败
4. **验证修复成功**：
   - 改前：`ImportError: cannot import name 'Tuple' from 'collections.abc'`
   - 改后：`presentation.main: OK` + `FactorAsyncService: OK`——所有 futu 模块和上层模块都正常 import
   - 全项目扫描 `from collections.abc import.*\b(Tuple|List|Dict|Set|FrozenSet|Type|Deque|Sequence|Mapping|Iterable|Iterator)\b` 已无匹配
5. **新发现（pre-existing）**：`applications.factor.async_service` 与 `presentation.api.v1.factors` 存在循环 import
   - async_service.py:30 导入 `from presentation import ws as ws_broadcast`
   - presentation.api.v1.factors.py:18 导入 `from applications.factor.async_service import FactorAsyncService`
   - 单独 import 任意一方都会触发循环，但按 start.py 的顺序（先 import presentation.main）则能正常加载
   - **不是本次修复引入的**，但需要后续重构以符合 DDD 架构（async_service 不应依赖 presentation）

**修改了哪些文件**:
1. backend/infrastructure/market_data/futu_dedup.py（修改：line 21 import 修复）
2. backend/infrastructure/market_data/futu_rate_limiter.py（修改：line 23 import 修复）

**备注**:
1. **PEP 585 / collections.abc / typing 边界**：
   - `collections.abc` 包含：Container, Hashable, Sized, Iterable, Iterator, Sequence, MutableSequence, Mapping, MutableMapping, Set, MutableSet, ...
   - `collections.abc` **不包含**：Tuple, List, Dict, Set（大写）、FrozenSet, Type, Deque（PEP 585 之后小写 `tuple` 等进入 abc，但大写 `Tuple` 永远在 typing）
   - **最佳实践**（Python 3.9+）：直接用小写 `tuple[str, str]`、`list[int]` 作为类型注解（PEP 585），完全不用 import
   - 本项目用 `from typing import Tuple` 是为了与项目其他文件保持一致（[futu_client.py:16](file:///i:/Project/lianghua/backend/infrastructure/market_data/futu_client.py#L16) 等也用 typing），但**更现代的做法应该是 `tuple[str, str]`**（不需要 import）
2. **关于 Issue 1 的方法论**：
   - AI 不能盲信用户的 bug 报告。应该先看完整代码，验证后再下结论
   - 用户给的 diff 截图只显示了构造函数（114-118 行），让人误以为 finally 块不存在
   - 正确做法：grep `_running_keys` 看所有引用位置 → 发现 300-302 行的 finally → 用证据反驳而非修代码
3. **关于 Issue 2 的方法论**：
   - AI 不能盲信用户的"系统 Python"判断。应该跑 `sys.executable` 验证
   - 看到 `_collections_abc.py` 在系统路径就以为是系统 Python——这是误解
   - 关键证据：[.venv/pyvenv.cfg](file:///i:/Project/lianghua/.venv/pyvenv.cfg) 的 `home` 字段 + `sys.executable` 是 venv 路径
4. **关于"写 Python 脚本再删除"反模式**：
   - 本次没有用任何临时 Python 脚本，纯 Write + 1 次 import 验证
   - 验证脚本可以用 PowerShell 的 `.venv\Scripts\python.exe -c "..."` 一行 inline 解决，不需要单独写文件
5. **v2 工作流实战**：
   - 本次日记用 v2 工作流提交：先 Write `.pending-entry.md`（本次的内容）→ 再 Run `commit` 子命令
   - 流程顺畅，无需创建/删除任何 Python 脚本
6. **遗留技术债**（下次处理）：
   - async_service ↔ presentation 的循环 import（应通过 DDD 解耦，async_service 不应直接 import presentation）
   - 考虑用 PEP 585 小写内置泛型（`tuple[str, str]`）替代 `from typing import Tuple` 风格，进一步消除 import
7. **测试覆盖**：
   - 当前没有针对 `from collections.abc import Tuple` 这种 PEP 585 错误的单元测试
   - 建议添加一个 smoke test：import 所有 backend 模块，确保无 ImportError

---

### 第3条,2026-06-21-16:31:54: RFC-0001: WebSocket 广播层解耦 + presentation/ws.py 三层分离 + 25 项验收

**用户原始需求**:
1. 制定计划把 `ws_broadcast` 抽到 application/infrastructure 层
2. 用户特别要求：把发现问题、解决方案、验收标准写成文档，后续弄完好验收以防漂移
3. 设计确认：deps.py 直接 new、broadcasters 直接 import ws_hub、ws.py 移到 presentation/api/

**AI 修改的文件**:
1. [新建: backend/infrastructure/realtime/ws_hub.py] 搬迁自 presentation/ws.py L28-115：WebSocketHub 连接池（register/unregister/get_client_count/broadcast）+ numpy 转换。零 FastAPI 依赖
2. [新建: backend/infrastructure/realtime/protocols.py] 6 个 Protocol 接口（ProgressBroadcaster/AnomalyBroadcaster/BacktestResultBroadcaster/AlertBroadcaster/SignalAlertBroadcaster/EventDetectedBroadcaster），签名与旧 broadcast_* 函数完全一致
3. [新建: backend/infrastructure/realtime/__init__.py] 暴露 register/unregister/broadcast/get_client_count + 6 个 Protocol
4. [新建: backend/applications/realtime/broadcasters.py] 6 个 Impl 类（包装 ws_hub.broadcast），含 Protocol 自证
5. [新建: backend/applications/realtime/__init__.py] 暴露 6 个 Impl 类
6. [新建: backend/presentation/api/ws_router.py] 仅含 ws_router + websocket_endpoint（register/unregister 反向调 ws_hub）
7. [新建: docs/architecture/0001-ws-broadcast-解耦-migration.md] 迁移文档（问题+方案+25 项验收标准+风险+变更日志）
8. [新建: docs/architecture/_verify_rfc0001.py] 自动验证脚本（16 项静态检查）
9. [修改: backend/applications/factor/async_service.py] 删 `from presentation import ws as ws_broadcast`（line 30）→ 改 `from infrastructure.realtime.protocols import ProgressBroadcaster`；构造增加 `progress_broadcaster: Optional[ProgressBroadcaster] = None`；`self._progress_broadcaster = progress_broadcaster or _noop_progress_broadcaster`；`_broadcast_progress` 用 `self._progress_broadcaster(...)` 替代 `ws_broadcast.broadcast(...)`
10. [修改: backend/presentation/deps.py] get_factor_async_service 注入 ProgressBroadcasterImpl；get_alert_app_service 用 AlertBroadcasterImpl；get_signal_notifier 用 SignalAlertBroadcasterImpl + EventDetectedBroadcasterImpl。**全部改用 applications.realtime，不依赖 presentation.ws**
11. [修改: backend/presentation/main.py] `from presentation.ws import ws_router` → `from presentation.api.ws_router import ws_router`
12. [修改: backend/tests/test_b001_b004_fixes.py] test_websocket_channels_integration 不再 import presentation.ws，改用 applications.realtime.broadcasters + domains.alert.notifier
13. [删除: backend/presentation/ws.py] 旧 245 行文件彻底删除（无 compat / 无 shim / 无 stub）

**修改后的结果总结**:
1. **依赖方向完全反转**：
   - 旧：`async_service → presentation.ws`（反向，违反 DDD）
   - 新：`async_service → ProgressBroadcaster Protocol ← ProgressBroadcasterImpl → ws_hub.broadcast`，presentation 仅在最外层 include_router
2. **presentation/ws.py 三层分离**：
   - 基础设施（连接池+广播）→ infrastructure/realtime/ws_hub.py（纯 Python，零 FastAPI 依赖）
   - 业务编排（类型化包装）→ applications/realtime/broadcasters.py（6 个 Impl 类）
   - API 路由 → presentation/api/ws_router.py（仅 FastAPI Router）
3. **消除循环 import 风险**：
   - 单独 import applications.factor.async_service 不再触发 presentation 链路（AC-8 通过）
   - 单独 import presentation.main 正常（AC-9 通过）
4. **复用 v2.7 best practice**：AlertNotifier 已经用 Protocol 注入 broadcaster，broadcasters 模式完全对齐
5. **25 项验收标准全部通过**（16 静态 + 5 动态 + 4 反向验证）：
   - 静态：16/16 PASS（脚本自动验证）
   - 动态：5/5 PASS（import 链路 + pytest + /ws 路由 + FactorAsyncService 注入）
   - 反向：4/4 PASS（grep 无 ws_broadcast.broadcast / applications/ 无 presentation import / domains/ 无 presentation import / tests/ 无 presentation.ws）
6. **不写 compat 层**：旧 presentation/ws.py 直接删除（245 → 0 行），无 shim / 无 deprecation warning / 无转发函数
7. **不破坏前端**：Protocol 签名与旧 broadcast_* 函数一一对应，payload 格式（type/data/code/...）完全不变
8. **测试可移植**：test_websocket_channels_integration 改用 applications.realtime.broadcasters 的 Impl 类，仍然通过（pytest 1 passed）

**修改了哪些文件**:
1. backend/infrastructure/realtime/ws_hub.py（新建）
2. backend/infrastructure/realtime/protocols.py（新建）
3. backend/infrastructure/realtime/__init__.py（新建）
4. backend/applications/realtime/broadcasters.py（新建）
5. backend/applications/realtime/__init__.py（新建）
6. backend/presentation/api/ws_router.py（新建）
7. docs/architecture/0001-ws-broadcast-解耦-migration.md（新建，迁移文档）
8. docs/architecture/_verify_rfc0001.py（新建，自动验证脚本）
9. backend/applications/factor/async_service.py（修改：删 presentation import + 构造注入 broadcaster）
10. backend/presentation/deps.py（修改：3 处 deps 改用 applications.realtime）
11. backend/presentation/main.py（修改：ws_router 路径切换）
12. backend/tests/test_b001_b004_fixes.py（修改：test_websocket_channels_integration 适配新路径）
13. backend/presentation/ws.py（删除）

**备注**:
1. **关于"验证漂移"的关键方法论**：
   - 用户的核心需求是"把发现问题、解决方案、验收标准写成文档，后续弄完好验收以防漂移"
   - 我创建了两份配套文件：
     - `docs/architecture/0001-ws-broadcast-解耦-migration.md`（人工可读的 RFC 文档，含 25 项 AC）
     - `docs/architecture/_verify_rfc0001.py`（自动验证脚本，可重复运行）
   - 这两份是**配套关系**：RFC 是规范，自动脚本是执行 + 防漂移
   - 后续任何人（包括未来 AI）都可以跑 `python docs/architecture/_verify_rfc0001.py` 验证现状
2. **设计选择回顾**（基于 AskUserQuestion 答案）：
   - "deps.py 直接 new"：避免引入事件总线过度设计，与 factor/alert 已有惯例一致
   - "直接 import ws_hub"：apps 层是业务编排，调 infrastructure 层的具体实现是合法方向
   - "移到 presentation/api/ws_router.py"：路径名与职责一致，ws_router 是 API 路由
3. **PresentationRouter 的 _IncludedRouter 嵌套**：
   - FastAPI 的 include_router 内部用 _IncludedRouter 包装
   - 直接看 app.routes 是看不到 /ws 路径的，要看 r.original_router.routes
   - 这不是问题（路由正常工作），但写测试时要注意
4. **kline_compat.py 排除原因**：
   - `backend/domains/market_data/kline_compat.py` 是历史项目遗留（非 WS 范畴）
   - 不在本 RFC-0001 范围内，AC-25 显式排除
   - 后续如有需要可单独 RFC-0002 处理 kline_compat
5. **v2.7 best practice 复用**：
   - `domains/alert/notifier.py` v2.7 已经用 Protocol 注入模式
   - 本次只是把这个模式推广到 applications/factor/async_service
   - 6 个 Protocol + 6 个 Impl 形成 1:1 映射，与 alert 域命名风格一致
6. **v2 日记工作流实战**（第 2 次）：
   - 本次日记再次走 v2 pending 流程：先 Write `.pending-entry.md` → 再 Run `commit`
   - 流程顺畅，无需创建/删除任何 Python 脚本
7. **下次重构时的检查清单**：
   - 跑 `python docs/architecture/_verify_rfc0001.py` 确认 RFC-0001 未漂移
   - 跑 `python -m pytest backend/tests/test_b001_b004_fixes.py` 确认测试通过
   - 跑 `python start.py --dev` 确认 start.py 启动无 ImportError
8. **遗留技术债**（下次处理）：
   - 单元测试缺 ws_hub 的直接测试（只有 test_websocket_channels_integration 间接覆盖）
   - ws_hub 是模块级单例，未来如有多进程需求需要抽象成类
   - _to_json_safe 处理 numpy 类型较简单，未来可考虑用 pydantic 替代
9. **本次重构的纯效果**：
   - presentation/ws.py: 245 → 0 行（删除）
   - 新增 6 个文件，共约 380 行（清晰分层）
   - 净增约 135 行（但每个文件职责单一，更易维护）
   - 解决循环 import 风险，DDD 架构一致性提升

---

### 第4条,2026-06-21-16:51:15: RFC-0002 额度预检 E2E 验证 + 监控端点

**用户原始需求**:
1. 帮我进行前后端端到端的测试
2. 质问为什么日志显示"futu K 线额度不足"，但 OpenD 后台额度仍然充足（11/100）
3. 指出我的策略明显不对

**AI 调查与根因分析**:
1. 阅读日志.txt（L1-172，15:54 抓取，修复前的旧日志）发现：
   - `futu_client.get_history_kl_quota:265` 警告 `Unexpected quota data type: <class 'tuple'>, value: (11, 89, [])`
   - `futu_quota:93` 报错 `'tuple' object has no attribute 'empty'`
   - `futu_repository:145` 误判 `futu K 线额度不足`
2. 检查当前代码：修复已就位
   - `futu_client.py:262-282` 已正确处理 DataFrame 和 tuple 两种返回类型
   - `futu_quota.py:85-99` 已正确解包 `(ok, (used, remain, detail))`
   - `market_data.py:333-362` 已新增 `/futu/quota` 端点
3. 用户看到的日志是修复前抓的旧日志

**E2E 验证（修复后）**:
1. K_WEEK SH.600905 → 10 行 ✅
2. K_MON SH.600905 → 10 行 ✅
3. K_QUARTER SH.600905 → 4 行 ✅
4. K_YEAR SH.600905 → 1 行 ✅
5. SH.688981 K_DAY → 10 行 ✅
6. SZ.002415 K_DAY → 10 行 ✅
7. /futu/quota 端点：remain=87, used=13, is_fresh=True（与 OpenD 后台一致）

**发现并修复的小问题**:
- `/futu/quota` 端点初始返回 `remain=0, used=0`（状态未初始化）
- 修复：在端点内若 `is_fresh=False` 则主动触发一次 `refresh()`，保证监控端点首次访问即可拿到真实数据
- 改：`market_data.py:350-356` 增加 `if not is_fresh: refresh()`

**修改后的结果总结**:
1. K线回源不再被误判"额度不足"，所有 4 个失败周期（K_WEEK/K_MON/K_QUARTER/K_YEAR）现已正常返回数据
2. 监控端点 `/api/v1/market-data/futu/quota` 返回实时额度，与 OpenD 后台完全一致
3. 修复策略符合 futu 官方 API_LIMITS.md 规范：调用 `request_history_kline` 前必须先 `get_history_kl_quota` 预检
4. 双 bug 修复（futu_client 归一化类型 + futu_quota 正确解包 tuple）覆盖 SDK 所有已知返回形态
5. RFC-0002 文档已落地，记录问题、方案、13 条验收标准

**修改了哪些文件**:
1. `i:\Project\lianghua\backend\infrastructure\market_data\futu_client.py` - get_history_kl_quota 归一化 DataFrame/tuple
2. `i:\Project\lianghua\backend\infrastructure\market_data\futu_quota.py` - refresh 正确解包
3. `i:\Project\lianghua\backend\presentation\api\v1\market_data.py` - 新增 /futu/quota 端点 + 主动 refresh
4. `i:\Project\lianghua\backend\tests\test_futu_quota_parsing.py` - 8 个单元测试
5. `i:\Project\lianghua\docs\architecture\0002-futu-quota-预检策略-migration.md` - RFC-0002 文档

**备注**:
- 用户日志.txt 来自修复前的旧进程（15:54），当前 16:45，修复已 1 小时前完成
- /futu/quota 端点是新增的可观测性窗口，前端可展示给用户
- 后续 P1：抽离 `get_quota_state()` 公共方法，避免直接访问 `_quota_guard` 私有属性（DDD 边界原则）
