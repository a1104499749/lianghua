# 受保护 Skill 名单

> **位置**：`.trae/skills/eval-harness/evolution/protected-skills.txt`
> **维护人**：项目 owner
> **修改时机**：每次修改必须写对话日记

---

## 当前受保护 Skill（2026-06-21）

| Skill | 保护原因 |
|---|---|
| **eval-harness** | 自进化框架本身（修改需谨慎，影响所有 skill 评估） |
| **arch-audit** | 架构约束检查（违反约束会自动 bump 失败） |
| **code-review** | DDD 架构感知代码审查（影响 PR 合并门禁） |
| **skill-creator** | 创建 skill 的元 skill（保护创建流程） |
| **skill-metrics** | skill 健康度指标（保护评估体系） |

---

## 文件格式

```text
# eval-harness · protected skills (self-evolution 安全边界)
#
# 规则：以下 skill 的版本 bump 必须人工 review 后才能生效。
# 原因：这些是项目核心 skill，错误更新会破坏整个 skills 体系。
#
# 文件格式：
# - 一行一个 skill 名
# - 行首允许 `- ` 前缀
# - 行尾 `: 说明` 可选，会被忽略
# - `#` 开头为整行注释
# - 空行忽略

eval-harness
arch-audit
code-review
skill-creator
skill-metrics
```

---

## 保护逻辑（is_protected 函数）

```python
def is_protected(name: str) -> bool:
    """解析 protected-skills.txt 跳过 # 注释行 + 接受 `- name : 说明` 格式。"""
    if not PROTECTED_FILE.exists():
        return False
    for line in PROTECTED_FILE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("-"):
            s = s[1:].strip()
        if ":" in s:
            s = s.split(":", 1)[0].strip()
        if s == name:
            return True
    return False
```

---

## 添加/移除流程

### 添加新受保护 skill
1. 编辑 `.trae/skills/eval-harness/evolution/protected-skills.txt`
2. 加一行：`<skill_name>`
3. 写对话日记（`docs/diary/conversation-diary1.md`）
4. 跑 `python .trae/skills/eval-harness/scripts/evolution.py list` 验证

### 临时绕过保护（不推荐）
1. 从 `protected-skills.txt` 移除该行
2. 跑 `bump <skill> --reason "..."`
3. **必须**立即把该行加回去
4. 写对话日记说明绕过原因

### 永久解除保护
1. 评估该 skill 的风险等级
2. 团队 review
3. 移除该行
4. 写对话日记

---

## 关联

- [evolution-tracker.md](evolution-tracker.md) — 5 子系统总览
- [eval-harness SKILL.md](../../../.trae/skills/eval-harness/SKILL.md) — 完整框架
