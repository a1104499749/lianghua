#!/usr/bin/env python3
"""
PDF交易记录处理脚本
======================
功能：
1. 从PDF对账单中提取交易记录
2. 从PDF持仓证明中提取持仓记录
3. 去重后写入03001204327438_SecuritiesBalanceStatement.json
4. 管理历史PDF记录到HistoricalProofOfStake.json

支持模式：
- 全量模式：重新处理所有PDF文件（默认）
- 增量模式：只处理新的未处理过的PDF文件

使用方法：
  python process_pdf_statement.py           # 全量模式
  python process_pdf_statement.py --incremental  # 增量模式
  python process_pdf_statement.py --pdf filename.pdf  # 处理单个PDF
"""

import json
import os
import re
import sys
import argparse
from pathlib import Path
from datetime import datetime

# 添加项目根目录到路径，以便导入 core.data_cache
PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
sys.path.insert(0, str(PROJECT_ROOT))

try:
    import pdfplumber
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print("  [提示] pdfplumber未安装，PDF解析功能受限")
    print("  [提示] 可运行: pip install pdfplumber")

# ============ 路径配置 ============
SCRIPT_DIR = Path(__file__).parent.resolve()
PDF_DIR = SCRIPT_DIR / "交易记录PDF"
BALANCE_FILE = SCRIPT_DIR / "03001204327438_SecuritiesBalanceStatement.json"  # 交易记录
HISTORICAL_FILE = SCRIPT_DIR / "03001204327438_HistoricalProofOfStake.json"     # 历史PDF记录
PROOF_FILE = SCRIPT_DIR / "03001204327438_ProofOfStake.json"                     # 当前持仓记录


def load_json(path):
    """加载JSON文件"""
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"  [警告] 加载文件失败 {path}: {e}")
    return []


def save_json(path, data):
    """保存JSON文件"""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_unique_key(record):
    """生成记录的唯一键，用于去重"""
    if not isinstance(record, dict):
        return None
    
    if "交收日期" in record:
        key_fields = [
            str(record.get("交收日期", "")),
            str(record.get("证券代码", "")),
            str(record.get("成交数量", "")),
            str(record.get("成交金额", ""))
        ]
    elif "证券代码" in record and "股份余额" in record:
        key_fields = [
            str(record.get("证券代码", "")),
            str(record.get("股份余额", "")),
            str(record.get("资金账号", ""))
        ]
    else:
        key_fields = []
        for k in sorted(record.keys()):
            key_fields.append(str(record.get(k, "")))
    
    return "|".join(key_fields)


def get_existing_keys():
    """获取已存在记录的去重键集合"""
    existing_records = load_json(BALANCE_FILE)
    keys = set()
    for record in existing_records:
        key = get_unique_key(record)
        if key:
            keys.add(key)
    return keys


def get_processed_pdfs():
    """获取已处理过的PDF文件名集合"""
    historical_proofs = load_json(HISTORICAL_FILE)
    return set(p.get("filename") for p in historical_proofs)


def extract_records_from_pdf(pdf_path):
    """
    从PDF文件中提取记录
    根据PDF类型自动处理：
    - 对账单：提取交易记录
    - 持仓证明：提取持仓记录
    """
    print(f"  [处理] 正在分析: {pdf_path.name}")
    
    records = []
    
    if not PDF_AVAILABLE:
        print(f"  [跳过] PDF解析库不可用，跳过: {pdf_path.name}")
        return records
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            first_page_text = pdf.pages[0].extract_text() if pdf.pages else ""
            
            if "客户账户对账单" in first_page_text:
                print(f"  [类型] 对账单 - 提取交易记录")
                records = extract_transaction_records(pdf)
            elif "客户账户持仓证明" in first_page_text:
                print(f"  [类型] 持仓证明 - 提取持仓记录")
                records = extract_holding_records(pdf)
            else:
                print(f"  [类型] 未知类型")
    
    except Exception as e:
        print(f"  [错误] 解析PDF失败 {pdf_path.name}: {e}")
    
    print(f"  [提取] 从 {pdf_path.name} 提取到 {len(records)} 条记录")
    return records


def extract_transaction_records(pdf):
    """从对账单PDF提取交易记录"""
    records = []
    transaction_columns = None
    
    for page in pdf.pages:
        tables = page.extract_tables()
        for table in tables:
            if not table or len(table) < 1:
                continue
            
            header_row = table[0]
            
            is_transaction_table = False
            
            header_str = str(header_row).lower()
            has_date = any("日期" in str(cell).lower() for cell in header_row if cell)
            has_account = any("资金" in str(cell).lower() or "账号" in str(cell).lower() for cell in header_row if cell)
            has_business = any("业务" in str(cell).lower() for cell in header_row if cell)
            has_code = any("代码" in str(cell).lower() for cell in header_row if cell)
            
            if has_date or has_account or has_business or has_code:
                is_transaction_table = True
                transaction_columns = len(header_row)
            elif transaction_columns is not None and len(table[0]) == transaction_columns:
                is_transaction_table = True
            
            if is_transaction_table:
                is_header = has_date or has_account or has_business or has_code
                start_row = 1 if is_header else 0
                
                for row in table[start_row:]:
                    if not row or len(row) < 3:
                        continue
                    
                    first_col = str(row[0]).strip() if row[0] else ""
                    if len(first_col) == 8 and first_col.isdigit():
                        record = parse_transaction_row(row)
                        if record:
                            records.append(record)
    
    return records


def extract_holding_records(pdf):
    """从持仓证明PDF提取持仓记录"""
    records = []
    
    for page in pdf.pages:
        tables = page.extract_tables()
        for table in tables:
            if not table or len(table) < 2:
                continue
            
            header_row = table[0]
            header_str = str(header_row).lower()
            
            if "证券持仓" in header_str or "资金账号" in header_str:
                for row in table[1:]:
                    if not row or len(row) < 3:
                        continue
                    
                    record = parse_holding_row(row)
                    if record:
                        records.append(record)
    
    return records


def parse_transaction_row(row):
    """解析交易记录表格行"""
    cleaned_row = [str(cell).strip().replace('\n', '') if cell else "" for cell in row]
    
    if len(cleaned_row) >= 10:
        try:
            record = {
                "交收日期": cleaned_row[0],
                "资金账号": cleaned_row[1],
                "业务说明": cleaned_row[2],
                "证券代码": cleaned_row[3],
                "证券名称": cleaned_row[4],
                "成交价格": safe_float(cleaned_row[5]),
                "成交数量": safe_float(cleaned_row[6]),
                "成交金额": safe_float(cleaned_row[7]),
                "证券余额": safe_float(cleaned_row[8]),
                "资金发生数": safe_float(cleaned_row[9])
            }
            
            if len(cleaned_row) > 10:
                record["资金本次余额"] = safe_float(cleaned_row[10])
            if len(cleaned_row) > 11:
                record["总佣金"] = safe_float(cleaned_row[11])
            if len(cleaned_row) > 12:
                record["净佣金"] = safe_float(cleaned_row[12])
            if len(cleaned_row) > 13:
                record["印花税"] = safe_float(cleaned_row[13])
            if len(cleaned_row) > 14:
                record["过户费"] = safe_float(cleaned_row[14])
            if len(cleaned_row) > 15:
                record["币种"] = cleaned_row[15]
            if len(cleaned_row) > 16:
                record["其他费"] = safe_float(cleaned_row[16])
            
            if record.get("交收日期") and len(record["交收日期"]) == 8 and record["交收日期"].isdigit():
                return record
        except Exception:
            pass
    
    return None


def parse_holding_row(row):
    """解析持仓记录表格行"""
    cleaned_row = [str(cell).strip().replace('\n', '') if cell else "" for cell in row]
    
    if len(cleaned_row) >= 5:
        try:
            record = {
                "资金账号": cleaned_row[0],
                "市场": cleaned_row[1],
                "证券账号": cleaned_row[2],
                "证券名称": cleaned_row[3],
                "证券代码": cleaned_row[4]
            }
            
            if len(cleaned_row) > 5:
                record["证券类别"] = cleaned_row[5]
            if len(cleaned_row) > 6:
                record["股份余额"] = safe_float(cleaned_row[6])
            if len(cleaned_row) > 7:
                record["股份可用"] = safe_float(cleaned_row[7])
            if len(cleaned_row) > 8:
                record["市值"] = safe_float(cleaned_row[8])
            if len(cleaned_row) > 9:
                record["上日余额"] = safe_float(cleaned_row[9])
            if len(cleaned_row) > 10:
                record["币种"] = cleaned_row[10]
            if len(cleaned_row) > 11:
                record["股份性质"] = cleaned_row[11]
            if len(cleaned_row) > 12:
                record["买入成本"] = safe_float(cleaned_row[12])
            if len(cleaned_row) > 13:
                record["最新价"] = safe_float(cleaned_row[13])
            if len(cleaned_row) > 14:
                record["浮盈浮亏"] = safe_float(cleaned_row[14])
            
            if record.get("证券代码") or record.get("证券名称"):
                return record
        except Exception:
            pass
    
    return None


def safe_float(value):
    """安全转换为float"""
    try:
        if isinstance(value, str):
            value = value.replace(',', '').strip()
        return float(value)
    except:
        return 0.0


def mark_pdf_as_processed(pdf_filename, pdf_type="unknown"):
    """标记PDF为已处理"""
    historical_proofs = load_json(HISTORICAL_FILE)
    
    exists = any(p.get("filename") == pdf_filename for p in historical_proofs)
    
    if not exists:
        proof_entry = {
            "filename": pdf_filename,
            "import_time": datetime.now().isoformat(),
            "type": pdf_type
        }
        historical_proofs.append(proof_entry)
        save_json(HISTORICAL_FILE, historical_proofs)
        print(f"  [记录] 已标记为已处理: {pdf_filename}")


def is_holding_record(record):
    """判断是否为持仓记录"""
    return "股份余额" in record or "证券持仓" in str(record.get("业务说明", ""))


def get_sql_cache():
    """获取SQLite缓存实例"""
    try:
        from core.data_cache import DataCache
        from config import DB_PATH
        return DataCache(DB_PATH)
    except Exception as e:
        print(f"  [警告] SQLite不可用: {e}")
        return None


def process_pdfs(pdf_files, incremental=False):
    """处理PDF文件"""
    print("=" * 60)
    print("PDF交易记录处理工具")
    print("=" * 60)

    # 初始化SQLite缓存
    sql_cache = get_sql_cache()
    if sql_cache:
        print(f"  [信息] SQLite缓存已启用")

    # 加载现有记录
    existing_transactions = load_json(BALANCE_FILE)
    existing_holdings = load_json(PROOF_FILE)

    # 获取现有唯一键
    transaction_keys = set()
    for record in existing_transactions:
        key = get_unique_key(record)
        if key:
            transaction_keys.add(key)

    holding_keys = set()
    for record in existing_holdings:
        key = get_unique_key(record)
        if key:
            holding_keys.add(key)

    processed_pdfs = get_processed_pdfs()

    print(f"  [信息] 现有交易记录数: {len(existing_transactions)}")
    print(f"  [信息] 现有持仓记录数: {len(existing_holdings)}")
    print(f"  [信息] 已处理PDF数: {len(processed_pdfs)}")
    print(f"  [模式] {'增量模式' if incremental else '全量模式'}")

    if incremental:
        new_pdf_files = [f for f in pdf_files if f.name not in processed_pdfs]
        print(f"  [信息] 发现新PDF文件: {len(new_pdf_files)}")
        pdf_files = new_pdf_files

    if not pdf_files:
        print("  [信息] 没有需要处理的PDF文件")
        return

    new_transactions = []
    new_holdings = []

    for pdf_file in pdf_files:
        records = extract_records_from_pdf(pdf_file)

        for record in records:
            record["source_pdf"] = pdf_file.name
            key = get_unique_key(record)

            if is_holding_record(record):
                if key and key not in holding_keys:
                    new_holdings.append(record)
                    holding_keys.add(key)
            else:
                if key and key not in transaction_keys:
                    new_transactions.append(record)
                    transaction_keys.add(key)

        mark_pdf_as_processed(pdf_file.name, "balance_statement")

    # 保存交易记录到JSON
    if new_transactions:
        all_transactions = existing_transactions + new_transactions
        save_json(BALANCE_FILE, all_transactions)
        print(f"  [成功] 新增交易记录(JSON): {len(new_transactions)}")

        # 同时保存到SQLite
        if sql_cache:
            count = sql_cache.save_trade_records(new_transactions)
            print(f"  [成功] 新增交易记录(SQLite): {count}")

    # 保存持仓记录到JSON
    if new_holdings:
        all_holdings = existing_holdings + new_holdings
        save_json(PROOF_FILE, all_holdings)
        print(f"  [成功] 新增持仓记录(JSON): {len(new_holdings)}")

        # 同时保存到SQLite
        if sql_cache:
            count = sql_cache.save_holding_records(new_holdings)
            print(f"  [成功] 新增持仓记录(SQLite): {count}")

    if not new_transactions and not new_holdings:
        print(f"  [信息] 无新记录需要添加")


def repair_missing_records(fix_fields=False):
    """修复缺失的记录 - 重新从PDF提取并补齐"""
    import time
    start_time = time.time()

    print("=" * 60)
    print("[TOOL] 修复模式 - 补齐缺失记录")
    print("=" * 60)

    # 初始化SQLite缓存
    sql_cache = get_sql_cache()

    # 加载现有记录
    existing_transactions = load_json(BALANCE_FILE)
    existing_holdings = load_json(PROOF_FILE)

    print(f"  [信息] 当前交易记录数: {len(existing_transactions)}")
    print(f"  [信息] 当前持仓记录数: {len(existing_holdings)}")

    # 构建现有记录的字典
    transaction_dict = {}
    for record in existing_transactions:
        key = get_unique_key(record)
        if key:
            transaction_dict[key] = record

    holding_dict = {}
    for record in existing_holdings:
        key = get_unique_key(record)
        if key:
            holding_dict[key] = record

    # 重新从所有PDF提取记录
    pdf_files = sorted(PDF_DIR.glob("*.pdf"))
    print(f"  [信息] 发现PDF文件: {len(pdf_files)}")

    # 从PDF提取所有可能的记录
    pdf_transactions = {}
    pdf_holdings = {}

    for pdf_file in pdf_files:
        records = extract_records_from_pdf(pdf_file)
        for record in records:
            record["source_pdf"] = pdf_file.name
            key = get_unique_key(record)
            if key:
                if is_holding_record(record):
                    pdf_holdings[key] = record
                else:
                    pdf_transactions[key] = record

    print(f"  [信息] 从PDF提取到交易记录: {len(pdf_transactions)}")
    print(f"  [信息] 从PDF提取到持仓记录: {len(pdf_holdings)}")

    # 找出缺失的记录
    missing_transactions = 0
    missing_holdings = 0
    updated_transactions = 0
    updated_holdings = 0

    new_transactions = []
    new_holdings = []

    # 检查缺失的交易记录
    for key, pdf_record in pdf_transactions.items():
        if key not in transaction_dict:
            existing_transactions.append(pdf_record)
            new_transactions.append(pdf_record)
            missing_transactions += 1

    # 检查缺失的持仓记录
    for key, pdf_record in pdf_holdings.items():
        if key not in holding_dict:
            existing_holdings.append(pdf_record)
            new_holdings.append(pdf_record)
            missing_holdings += 1

    # 如果需要修复字段
    if fix_fields:
        for key, pdf_record in pdf_transactions.items():
            if key in transaction_dict:
                existing_record = transaction_dict[key]
                has_missing_fields = False
                for field, value in pdf_record.items():
                    if field not in existing_record or existing_record[field] == "" or existing_record[field] == 0:
                        existing_record[field] = value
                        has_missing_fields = True
                if has_missing_fields:
                    updated_transactions += 1

        for key, pdf_record in pdf_holdings.items():
            if key in holding_dict:
                existing_record = holding_dict[key]
                has_missing_fields = False
                for field, value in pdf_record.items():
                    if field not in existing_record or existing_record[field] == "" or existing_record[field] == 0:
                        existing_record[field] = value
                        has_missing_fields = True
                if has_missing_fields:
                    updated_holdings += 1

    # 保存修复后的数据
    need_save = False

    if missing_transactions > 0 or updated_transactions > 0:
        save_json(BALANCE_FILE, existing_transactions)
        print(f"  [成功] 补齐交易记录(JSON): {missing_transactions} 条")
        if fix_fields:
            print(f"  [成功] 修复交易字段: {updated_transactions} 条")
        print(f"  [成功] 当前交易记录数: {len(existing_transactions)}")

        # 同步到SQLite
        if sql_cache and new_transactions:
            count = sql_cache.save_trade_records(new_transactions)
            print(f"  [成功] 补齐交易记录(SQLite): {count}")

        need_save = True

    if missing_holdings > 0 or updated_holdings > 0:
        save_json(PROOF_FILE, existing_holdings)
        print(f"  [成功] 补齐持仓记录(JSON): {missing_holdings} 条")
        if fix_fields:
            print(f"  [成功] 修复持仓字段: {updated_holdings} 条")
        print(f"  [成功] 当前持仓记录数: {len(existing_holdings)}")

        # 同步到SQLite
        if sql_cache and new_holdings:
            count = sql_cache.save_holding_records(new_holdings)
            print(f"  [成功] 补齐持仓记录(SQLite): {count}")

        need_save = True

    if not need_save:
        print(f"  [信息] 数据完整，无需修复")

    duration = time.time() - start_time
    print(f"  [耗时] 修复完成用时: {duration:.2f} 秒")

    print("\n" + "=" * 60)


def sync_to_sqlite():
    """将现有JSON数据同步到SQLite"""
    print("=" * 60)
    print("[TOOL] 同步模式 - JSON -> SQLite")
    print("=" * 60)

    sql_cache = get_sql_cache()
    if not sql_cache:
        print("  [错误] SQLite不可用")
        return

    # 加载JSON数据
    transactions = load_json(BALANCE_FILE)
    holdings = load_json(PROOF_FILE)

    print(f"  [信息] JSON交易记录数: {len(transactions)}")
    print(f"  [信息] JSON持仓记录数: {len(holdings)}")

    # 同步交易记录
    if transactions:
        count = sql_cache.save_trade_records(transactions)
        print(f"  [成功] 同步交易记录到SQLite: {count} 条")

    # 同步持仓记录
    if holdings:
        count = sql_cache.save_holding_records(holdings)
        print(f"  [成功] 同步持仓记录到SQLite: {count} 条")

    # 显示摘要
    summary = sql_cache.get_trade_summary()
    print(f"\n  [摘要] SQLite交易记录总数: {summary['total_count']}")
    if summary['by_type']:
        print(f"  [摘要] 按业务类型:")
        for item in summary['by_type'][:5]:
            print(f"    - {item['type']}: {item['count']} 笔")

    print("\n" + "=" * 60)
    print("同步完成!")
    print("=" * 60)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='PDF交易记录处理工具')
    parser.add_argument('--incremental', action='store_true', help='增量模式，只处理新PDF')
    parser.add_argument('--pdf', type=str, help='处理单个PDF文件')
    parser.add_argument('--repair', action='store_true', help='修复模式，补齐缺失记录')
    parser.add_argument('--fix-fields', action='store_true', help='修复模式+字段修复，补齐缺失字段')
    parser.add_argument('--force', action='store_true', help='强制全量重建，清空现有数据重新导入')
    parser.add_argument('--sync', action='store_true', help='同步模式，将现有JSON数据同步到SQLite')
    args = parser.parse_args()
    
    if args.force:
        # 强制全量重建
        print("  [模式] 强制全量重建")
        # 清空现有数据
        save_json(BALANCE_FILE, [])
        save_json(PROOF_FILE, [])
        save_json(HISTORICAL_FILE, [])
        print("  [信息] 已清空现有数据")
        # 处理所有PDF
        pdf_files = sorted(PDF_DIR.glob("*.pdf"))
        print(f"  [信息] 发现PDF文件: {len(pdf_files)}")
        process_pdfs(pdf_files, incremental=False)
    elif args.sync:
        # 同步模式
        sync_to_sqlite()
    elif args.fix_fields:
        # 修复模式+字段修复
        repair_missing_records(fix_fields=True)
    elif args.repair:
        # 修复模式
        repair_missing_records(fix_fields=False)
    elif args.pdf:
        # 处理单个PDF
        pdf_path = PDF_DIR / args.pdf
        if pdf_path.exists():
            print(f"  [处理单个文件] {args.pdf}")
            process_pdfs([pdf_path], incremental=False)
        else:
            print(f"  [错误] 文件不存在: {pdf_path}")
            return
    else:
        # 处理所有PDF
        pdf_files = sorted(PDF_DIR.glob("*.pdf"))
        print(f"  [信息] 发现PDF文件: {len(pdf_files)}")
        process_pdfs(pdf_files, incremental=args.incremental)
    
    print("\n" + "=" * 60)
    print("处理完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()
