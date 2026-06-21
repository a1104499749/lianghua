---
alwaysApply: true
description: 每次开发任务完成后，AI 必须向 docs/diary/conversation-diary1.md 追加一条对话日记。触发条件：Bug修复、架构决策、DDD重构、新功能、跨领域修改。不触发：简单查询、纯配置调整、纯文档更新。
---

# 10. 对话日记规则（始终生效）

> 本规则 `alwaysApply: true`，每次对话均注入上下文，确保 AI 在任务完成时 100% 执行日记写入。
> 写入目标文件：`docs/diary/conversation-diary1.md`（单文件追加，最多 100 条）

## 执行时机（强制）

**每次完成以下类型任务后，必须立即执行日记写入，不得拖延**：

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

## 标准工作流（v2 — 禁止"临时 Python 脚本"反模式）

**完整流程见** [`.trae/skills/conversation-diary/SKILL.md`](../skills/conversation-diary/SKILL.md)

**两步走**：

1. **AI 用 Write 工具写** `docs/diary/.pending-entry.md`（**唯一动作**）
   - 内容 = 条目正文（纯文本，**不要写编号/时间戳**，脚本会自动加）
   - 中文内容必须是合法 UTF-8
2. **AI 运行** `python .trae/skills/conversation-diary/scripts/append_diary.py commit --title "本次任务标题"`

脚本自动完成：
- 编号管理（当前最大编号 + 1）
- 时间戳（Asia/Shanghai）
- 编码自动探测（UTF-8 → UTF-8-sig → GB18030）
- 写后回读验证（防止再次污染）
- 清空 `.pending-entry.md`（保留空文件）

**禁止的反模式**：
- ❌ 创建临时 Python 脚本写日记再删除
- ❌ `cat << EOF >> diary.md` 追加（编码不可控）
- ❌ `open("diary.md", "a", encoding="utf-8")`（不验证）

## 写入目标（唯一）

`docs/diary/conversation-diary1.md`

**路径关联性约束**：
- 必须使用相对于项目根目录的相对路径（官方最佳实践）
- 不得写入其他文件（如 `conversation-log.md` 等历史路径已废弃）
- 文件不存在时自动创建，已存在时在文件末尾追加

## 编码硬约束（v2 新增）

1. **正式日记文件**：必须 UTF-8（无 BOM）
2. **`.pending-entry.md`**：必须 UTF-8（AI Write 工具默认）
3. **禁止** `errors="replace"` 后直接写入正式文件（会导致中文变 `?`）
4. **历史文件迁移**：若文件已损坏为 GBK / 含 `?` 字符，运行 `python append_diary.py migrate` 一次性迁移

## 条目格式

```markdown
### 第N条,YYYY-MM-DD-HH:mm:ss: 对话标题

**用户原始需求**:
1. 详细需求
2. 详细需求
3. 详细需求....

**AI修改的函数**:
1. [新增/修改/删除: 函数名] 改动说明
2. ....

**修改后的结果总结**:
1. 详细结果，比如改善了什么，优化了什么，新增了什么，删除了什么。
2. 详细结果
3. 详细结果....

**修改了哪些文件**:
1. 文件路径
2. 文件路径
3. 文件路径....

**备注**:
1. 有特殊注意事项，写在这里。
2. ...
```

## 执行要求

- **强制执行**：任务完成后必须检查是否满足触发条件，满足则立即写日记
- **顺序**：新条目追加到文件末尾（文件头部说明"从下往上记录"已改为末尾追加）
- **编号**：条目编号递增，读取文件现有最大编号 +1
- **敏感信息**：密码/密钥/Token 禁止写入
- **模板参考**：`docs/diary/conversation-diary_模版.md`

## 自检清单（写日记前必须确认）

1. ☑ 当前任务是否属于"必须写日记"类型？
2. ☑ 目标文件路径是否为 `docs/diary/conversation-diary1.md`？
3. ☑ 是否使用 `.pending-entry.md` + `commit` 工作流？（禁止临时 Python 脚本）
4. ☑ `.pending-entry.md` 是否为合法 UTF-8？（AI 写入时检查）
5. ☑ 条目编号是否为现有最大编号 +1？（脚本自动处理）
6. ☑ 是否包含用户原始需求、修改文件、结果总结、文件清单四要素？
7. ☑ 是否排除了敏感信息？
