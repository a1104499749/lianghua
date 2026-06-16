# scripts/ci/ - CI 辅助脚本（零依赖、纯 stdlib）

> **职责**：为 `.gitlab-ci.yml` 和 `.gitea-ci/workflow.yaml` 提供 4 个原子化检查脚本。
> 所有脚本**不依赖第三方包**，仅用 Python 3.13 stdlib，CI 容器里无需 `pip install` 即可跑。

## 脚本列表

| 脚本 | 用途 | 何时跑 | 阻塞？ |
|---|---|---|---|
| `check_python_version.py` | 验证当前 Python 满足 `start.py` 硬门禁 | 每次 lint 阶段 | ✅ |
| `verify_requirements.py` | `requirements.txt` 完整性预检（重复/空名/数量/钉子户） | 每次 lint 阶段 | ⚠️ 钉子户仅 WARN |
| `smoke_start.py` | `start.py` import 链 + venv 关键包 | smoke 阶段 | ✅ |
| `frontend_probe.py` | frontend 栈匹配 README（React 18 / TS 5.5 / Vite 5 / orval 8.17 / Biome 2.5 / pnpm 9+） | frontend 阶段 | ⚠️ 缺失时优雅跳过 |

## 关键约定

### Python 版本锁

- README 硬约束：`Python 3.13+ (已测试 3.13.12)`
- `start.py` 顶部 `_MIN_PY = (3, 12)` 是**保守值**（让 3.12 用户能装 3.13 wheel）
- **CI 锁 3.13**（与 README 一致，不应比 README 宽松）

**4 处必须同步**：
1. `.gitlab-ci.yml` 的 `PYTHON_VERSION`
2. `.gitea-ci/workflow.yaml` 的 `PYTHON_VERSION`
3. `scripts/ci/smoke_start.py` 的 `EXPECTED_MIN_PY`
4. `scripts/ci/check_python_version.py` 在 CI 里被调用的 `--min 3.13` 参数

### frontend 路径差异

- V2 文档：`backend/web/frontend/`
- 本仓库实际：`frontend/`（项目根）
- 脚本默认 `--frontend-dir frontend`，需要切回 V2 布局时传 `--frontend-dir backend/web/frontend`

## 调试

```powershell
# 本地复跑 4 个检查（不依赖 CI）
python scripts/ci/check_python_version.py --min 3.13
python scripts/ci/verify_requirements.py --file requirements.txt
python scripts/ci/smoke_start.py
python scripts/ci/frontend_probe.py
```

## 失败排查

| 错误 | 原因 | 修复 |
|---|---|---|
| `start.py sys.exit(1)` | Python 版本 < `_MIN_PY` | 装 3.13 或跑 `py -3.13 start.py` |
| `requirements.txt Duplicate package` | 同名包写了 2 次 | 合并/删除重复 |
| `VENV_DIR does not exist` | `venv:setup` job 没跑或失败 | 查 `bootstrap` 阶段日志 |
| `frontend probe: skipped` | `frontend/` 不存在 | 不是错误，等代码就位 |
| `frontend probe: FAIL` | 栈不匹配 README | 看 stack diff 报告，按 README 修正 |
