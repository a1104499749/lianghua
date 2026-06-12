# PDF交易记录处理工具

## 概述

本工具用于从PDF对账单和持仓证明中提取交易记录和持仓信息，支持增量导入、智能去重和数据修复功能。

## 文件结构

```
stock-data/BalanceStatement/
├── 交易记录PDF/                    # PDF文件存放目录
│   └── *.pdf                       # 对账单和持仓证明PDF
├── 03001204327438_SecuritiesBalanceStatement.json  # 交易记录文件
├── 03001204327438_ProofOfStake.json                # 持仓记录文件
├── 03001204327438_HistoricalProofOfStake.json     # 历史处理记录
└── process_pdf_statement.py                        # 处理脚本
```

## 核心功能

| 功能 | 说明 |
|-----|------|
| PDF解析 | 自动识别对账单和持仓证明，提取表格数据 |
| 智能分类 | 自动将记录分为交易记录和持仓记录 |
| 增量导入 | 只处理新的未处理过的PDF文件 |
| 智能去重 | 基于唯一键的哈希去重算法 |
| 数据修复 | 支持缺失记录和缺失字段的自动修复 |
| 强制重建 | 清空现有数据重新导入 |

## 使用命令

### 1. 全量模式（默认）

```bash
python process_pdf_statement.py
```

处理所有PDF文件，自动去重后分别保存到交易记录和持仓记录文件。

### 2. 增量模式

```bash
python process_pdf_statement.py --incremental
```

只处理新的未处理过的PDF文件，跳过已处理的文件。

### 3. 单文件模式

```bash
python process_pdf_statement.py --pdf filename.pdf
```

处理指定的单个PDF文件。

### 4. 修复模式

```bash
python process_pdf_statement.py --repair
```

重新扫描所有PDF，补齐缺失的记录。

### 5. 字段修复模式

```bash
python process_pdf_statement.py --fix-fields
```

重新扫描所有PDF，补齐缺失的记录并修复缺失的字段。

### 6. 强制重建模式

```bash
python process_pdf_statement.py --force
```

清空所有现有数据，重新从PDF导入。

## 设计思路

### 架构设计

```
┌─────────────────────────────────────────────────────────────┐
│                     PDF文件输入                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               PDF解析模块 (pdfplumber)                      │
│   - 自动识别PDF类型（对账单/持仓证明）                        │
│   - 表格数据提取                                            │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               数据分类模块                                   │
│   - 交易记录：包含交收日期、成交金额等字段                     │
│   - 持仓记录：包含股份余额、市值等字段                         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               智能去重模块                                   │
│   - 基于哈希表的O(1)查找                                     │
│   - 唯一键生成算法                                           │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│               数据持久化                                     │
│   - 交易记录 → SecuritiesBalanceStatement.json              │
│   - 持仓记录 → ProofOfStake.json                            │
│   - 历史记录 → HistoricalProofOfStake.json                   │
└─────────────────────────────────────────────────────────────┘
```

### 核心算法

#### 1. 唯一键生成算法

用于去重的核心算法，根据记录类型生成唯一标识符：

```python
def get_unique_key(record):
    """生成记录的唯一键"""
    if "交收日期" in record:
        # 交易记录：交收日期|证券代码|成交数量|成交金额
        key = f"{record.get('交收日期', '')}|{record.get('证券代码', '')}|{record.get('成交数量', '')}|{record.get('成交金额', '')}"
    elif "股份余额" in record:
        # 持仓记录：证券代码|股份余额|资金账号
        key = f"{record.get('证券代码', '')}|{record.get('股份余额', '')}|{record.get('资金账号', '')}"
    return key
```

#### 2. 哈希去重算法

使用Python的`set`数据结构实现高效去重：

```python
# 算法复杂度分析
# 时间复杂度：O(n) - 线性遍历
# 空间复杂度：O(n) - 存储所有唯一键
# 单次查找：O(1) - 哈希表查找

unique_keys = set()
for record in records:
    key = get_unique_key(record)
    if key not in unique_keys:
        unique_keys.add(key)
        # 添加新记录
```

#### 3. PDF类型识别

根据PDF第一页内容判断文件类型：

```python
def identify_pdf_type(first_page_text):
    if "客户账户对账单" in first_page_text:
        return "transaction"  # 交易记录
    elif "客户账户持仓证明" in first_page_text:
        return "holding"      # 持仓记录
    return "unknown"
```

## 性能分析

| 指标 | 数值 |
|-----|------|
| 处理速度 | ~93万条/秒（去重阶段） |
| 6073条记录处理时间 | ~0.0065秒（去重阶段） |
| 完整PDF解析时间 | ~55秒（8个PDF文件） |
| 内存占用 | 约100MB（6073条记录） |

## 数据格式

### 交易记录字段

| 字段 | 类型 | 说明 |
|-----|------|------|
| 交收日期 | string | 交易日期（YYYYMMDD） |
| 资金账号 | string | 资金账户号 |
| 业务说明 | string | 业务类型描述 |
| 证券代码 | string | 股票/基金代码 |
| 证券名称 | string | 证券名称 |
| 成交价格 | float | 成交单价 |
| 成交数量 | float | 成交数量 |
| 成交金额 | float | 成交总金额 |
| 证券余额 | float | 持仓余额 |
| 资金发生数 | float | 资金变动金额 |
| source_pdf | string | 来源PDF文件名 |

### 持仓记录字段

| 字段 | 类型 | 说明 |
|-----|------|------|
| 资金账号 | string | 资金账户号 |
| 市场 | string | 交易市场 |
| 证券账号 | string | 证券账户号 |
| 证券名称 | string | 证券名称 |
| 证券代码 | string | 证券代码 |
| 证券类别 | string | 证券类型 |
| 股份余额 | float | 持有数量 |
| 股份可用 | float | 可交易数量 |
| 市值 | float | 当前市值 |
| 买入成本 | float | 买入成本价 |
| 最新价 | float | 当前价格 |
| 浮盈浮亏 | float | 浮动盈亏 |
| source_pdf | string | 来源PDF文件名 |

## 依赖安装

```bash
pip install pdfplumber
```

## 使用建议

| 场景 | 推荐命令 |
|-----|---------|
| 首次导入 | `python process_pdf_statement.py` |
| 新增PDF文件 | `python process_pdf_statement.py --incremental` |
| 不小心删除了记录 | `python process_pdf_statement.py --repair` |
| 删除了记录的部分字段 | `python process_pdf_statement.py --fix-fields` |
| 数据混乱需要重建 | `python process_pdf_statement.py --force` |

## 注意事项

1. PDF文件需放置在`交易记录PDF/`目录下
2. 支持的PDF类型：客户账户对账单、客户账户持仓证明
3. 建议定期备份数据文件
4. 增量模式依赖`HistoricalProofOfStake.json`记录已处理的PDF文件

## 更新日志

| 版本 | 日期 | 更新内容 |
|-----|------|---------|
| v1.0 | 2026-05-07 | 初始版本，支持PDF解析和去重 |
| v1.1 | 2026-05-07 | 新增增量导入功能 |
| v1.2 | 2026-05-07 | 新增修复模式和字段修复功能 |
| v1.3 | 2026-05-07 | 分离交易记录和持仓记录到不同文件 |
