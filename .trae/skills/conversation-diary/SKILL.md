---
name: conversation-diary
description: 对话日记自动写入。AI 完成开发任务后，先 Write `.pending-entry.md`，再运行 `append_diary.py commit` 提交。本技能强制 UTF-8 编码，避开"临时 Python 脚本"反模式。
---

# 对话日记技能（v2 — 待办文件工作流）

## 核心原则

1. **避免"临时 Python 脚本"反模式**：AI 不再需要每次创建 Python 脚本追加条目、写完再删
2. **UTF-8 强制**：正式日记文件必须 UTF-8 编码
3. **零新依赖**：仅用 Python 标准库
4. **原子追加**：写后回读验证，避免再次污染

## 文件结构

```
docs/diary/
├── conversation-diary1.md          # 正式日记（UTF-8，单文件追加，最多100条）
├── .pending-entry.md               # 待办条目（AI 用 Write 工具直接写这个）
├── conversation-diary_模版.md      # 条目模版
└── conversation-diary1.md.bak.*    # 迁移时的备份（迁移成功后可删除）
```

## 工作流（AI 必读）

### 标准流程（2 步）

1. **Write `.pending-entry.md`**（AI 唯一动作）
   - 用 Write 工具写文件 `docs/diary/.pending-entry.md`
   - 内容 = 条目正文（**纯文本**，不要写编号 / 时间戳，脚本会自动加）
   - 中文内容必须是合法 UTF-8
   - 一次只写一条

2. **运行 `commit` 子命令**
   ```bash
   python .trae/skills/conversation-diary/scripts/append_diary.py commit --title "本次任务标题"
   ```
   脚本会：
   - 读取 `.pending-entry.md`
   - 读取正式日记（编码自动探测：UTF-8 → UTF-8-sig → GB18030）
   - 编号 = 当前最大编号 + 1
   - 追加条目（UTF-8 强制 + 写后回读验证）
   - 清空 `.pending-entry.md`（保留空文件，方便下次直接覆盖）

### 触发条件（与 10-diary.md 规则一致）

| 任务类型 | 是否写日记 |
|---------|-----------|
| Bug 修复 | ✅ 必须 |
| 架构决策 / DDD 重构 | ✅ 必须 |
| 新功能开发 | ✅ 必须 |
| 跨领域修改 | ✅ 必须 |
| 技术债务清理 | ✅ 必须 |
| 简单查询 / 问答 | ❌ 不写 |
| 纯配置调整 | ❌ 不写 |
| 纯文档更新 | ❌ 不写 |

## 脚本子命令

| 子命令 | 用途 | 示例 |
|--------|------|------|
| `peek` | 查看当前最大编号 | `python append_diary.py peek` |
| `commit` | 提交 `.pending-entry.md`（推荐） | `python append_diary.py commit --title "..."` |
| `migrate` | 一次性编码迁移（旧 GBK → UTF-8） | `python append_diary.py migrate` |
| `append` | 旧版 stdin 追加（已弃用） | `python append_diary.py append --title "..."` |

## 编码硬约束

1. **正式日记文件**：必须 UTF-8（无 BOM）
2. **写入路径**：`append_diary.py` 内部统一 `write_bytes(content.encode("utf-8"))`
3. **读侧编码探测**：UTF-8 → UTF-8-sig → GB18030（顺序尝试）
4. **写后回读验证**：写入后立即 `read_bytes().decode("utf-8")` 与内存内容对比
5. **禁止** `errors="replace"` 直接写入正式文件（会导致中文变 `?`）
6. **禁止** 业务代码 `import sqlite3`（参 [00-project-overview.md](../../00-project-overview.md)）

## 反模式（禁止）

❌ 创建一个临时 Python 脚本写日记，写完再删
❌ 用 `cat << EOF >> diary.md` 追加（编码不可控）
❌ 用 `open("diary.md", "a", encoding="utf-8")`（不验证）
❌ `errors="replace"` 后直接保存

## 正例

```bash
# 步骤 1：AI 用 Write 工具创建/覆盖 .pending-entry.md
# （这是 AI 在对话中执行的 Write 工具调用）

# 步骤 2：AI 在对话中执行 RunCommand
python .trae/skills/conversation-diary/scripts/append_diary.py commit \
    --title "futu-api 集成架构 v3.6 严格 DDD 重构"
```

输出示例：
```
已提交第 18 条到 I:\Project\lianghua\docs\diary\conversation-diary1.md
```

## 历史与迁移

- 2026-06-21：从 `peek/append` 模式重构为 `peek/commit/migrate` 模式
- 旧 `append --title` 接口保留（标记 `[已弃用]`）以保持向后兼容
- 历史损坏文件已用 `errors="replace"` 尽力恢复，损坏位置以 U+FFFD (`�`) 标记
- 中文完整率 90.9%，约 5047 个字符因原始文件 UTF-8 多字节序列被 `?` 注入而无法恢复
