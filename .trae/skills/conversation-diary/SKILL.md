---
name: conversation-diary
description: 对话日记写入技能。当完成 Bug修复、架构决策、DDD重构、新功能、跨领域修改等开发任务后，向 docs/diary/conversation-diary1.md 追加一条结构化日记。配合 .trae/rules/10-diary.md 规则（alwaysApply: true）实现 100% 触发。
---

# 对话日记写入 (conversation-diary)

**目的**：在开发任务完成后，向 `docs/diary/conversation-diary1.md` 追加一条结构化对话日记，记录用户需求、修改文件、结果总结。

## 何时触发

- 完成 Bug 修复后
- 完成架构决策 / DDD 重构后
- 完成新功能开发后
- 完成跨领域修改后
- 完成技术债务清理后
- 配合 `.trae/rules/10-diary.md`（alwaysApply: true）强制执行

**不触发**：简单查询、纯配置调整、纯文档更新

## 写入目标（唯一）

`docs/diary/conversation-diary1.md`

## 执行流程

### 步骤 1：判断是否需要写日记

检查当前任务是否属于"必须写日记"类型（Bug修复/架构决策/DDD重构/新功能/跨领域修改/技术债务清理）。
若属于"简单查询/纯配置调整/纯文档更新"，则跳过。

### 步骤 2：读取现有最大编号

读取 `docs/diary/conversation-diary1.md`，找到最后一个 `### 第N条` 标题，提取 N，新编号 = N + 1。
若文件不存在或无条目，新编号 = 1。

### 步骤 3：构造日记条目

按以下格式构造条目（时间戳用当前 Asia/Shanghai 时间）：

```markdown
### 第{N}条,{YYYY-MM-DD-HH:mm:ss}: {对话标题}

**用户原始需求**:
1. {需求1}
2. {需求2}

**AI修改的文件**:
1. [新增/修改/删除: {文件路径}] {改动说明}

**修改后的结果总结**:
1. {结果1}
2. {结果2}

**修改了哪些文件**:
1. {文件路径}
2. {文件路径}

**备注**:
1. {特殊注意事项}
```

### 步骤 4：追加写入文件

将构造好的条目追加到 `docs/diary/conversation-diary1.md` 文件末尾。

可使用脚本自动化步骤 2 和 4：

```bash
# 查看当前最大编号
python .trae/skills/conversation-diary/scripts/append_diary.py --peek

# 追加一条日记（title 和 body 通过参数传入，脚本自动处理编号和时间戳）
python .trae/skills/conversation-diary/scripts/append_diary.py --title "修复RSI/MACD TA-Lib优先" --body-file /tmp/diary_entry.md
```

## 自检清单（写入前必须确认）

1. ☑ 当前任务属于"必须写日记"类型？
2. ☑ 目标文件路径为 `docs/diary/conversation-diary1.md`？
3. ☑ 条目编号 = 现有最大编号 + 1？
4. ☑ 包含用户原始需求、修改文件、结果总结、文件清单四要素？
5. ☑ 排除了密码/密钥/Token 等敏感信息？

## 与规则的关系

| 组件 | 职责 | 配置 |
|------|------|------|
| `.trae/rules/10-diary.md` | 告诉 AI "必须做"（强制触发） | `alwaysApply: true` |
| `.trae/skills/conversation-diary/` | 告诉 AI "怎么做"（执行逻辑） | 按需加载 |

Rule 用 `alwaysApply: true` 确保 100% 注入上下文；Skill 封装执行细节，减少 AI 主观判断偏差。
