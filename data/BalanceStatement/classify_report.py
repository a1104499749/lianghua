#!/usr/bin/env python3
"""
股票交易分类统计报告生成器
============================
生成格式类似：交易分类统计报告.txt
分类：A股股票、货币基金、港股相关、其他业务
"""

import json
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# 路径配置
SCRIPT_DIR = Path(__file__).parent.resolve()
BALANCE_FILE = SCRIPT_DIR / "03001204327438_SecuritiesBalanceStatement.json"
OUTPUT_FILE = SCRIPT_DIR / "交易分类统计报告_最新.txt"


def load_data():
    """加载交易数据"""
    with open(BALANCE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def classify_transaction(transaction):
    """分类交易记录"""
    business = transaction.get("业务说明", "")
    
    if "基金" in business and "货币" in transaction.get("证券名称", ""):
        return "货币基金"
    elif "港股" in business:
        return "港股相关"
    elif "买入" in business or "卖出" in business:
        return "A股股票"
    else:
        return "其他业务"


def analyze_a_stock(transactions):
    """分析A股股票交易"""
    result = {
        "total_count": 0,
        "buy_count": 0,
        "sell_count": 0,
        "buy_amount": 0,
        "sell_amount": 0,
        "commission": 0,
        "stamp_tax": 0,
        "transfer_fee": 0,
        "securities": defaultdict(int),
        "time_dist": defaultdict(int)
    }
    
    for t in transactions:
        business = t.get("业务说明", "")
        if "买入" in business or "卖出" in business:
            result["total_count"] += 1
            amount = t.get("成交金额", 0)
            
            if "买入" in business:
                result["buy_count"] += 1
                result["buy_amount"] += amount
            else:
                result["sell_count"] += 1
                result["sell_amount"] += amount
            
            result["commission"] += t.get("总佣金", 0)
            result["stamp_tax"] += t.get("印花税", 0)
            result["transfer_fee"] += t.get("过户费", 0)
            
            name = t.get("证券名称", "")
            if name:
                result["securities"][name] += 1
            
            date = t.get("交收日期", "")[:6]
            if len(date) == 6:
                result["time_dist"][date] += 1
    
    return result


def analyze_fund(transactions):
    """分析货币基金"""
    result = {
        "total_count": 0,
        "business_types": defaultdict(int),
        "redemption_amount": 0,
        "purchase_amount": 0,
        "time_dist": defaultdict(int)
    }
    
    for t in transactions:
        business = t.get("业务说明", "")
        if "基金" in business and "货币" in t.get("证券名称", ""):
            result["total_count"] += 1
            result["business_types"][business] += 1
            
            amount = t.get("成交金额", 0)
            if "赎回" in business:
                result["redemption_amount"] += amount
            elif "申购" in business and "拨出" in business:
                result["purchase_amount"] += amount
            
            date = t.get("交收日期", "")[:6]
            if len(date) == 6:
                result["time_dist"][date] += 1
    
    return result


def analyze_hongkong(transactions):
    """分析港股相关"""
    result = {
        "total_count": 0,
        "business_types": defaultdict(int),
        "buy_amount": 0,
        "sell_amount": 0,
        "commission": 0,
        "stamp_tax": 0,
        "securities": defaultdict(int),
        "time_dist": defaultdict(int)
    }
    
    for t in transactions:
        business = t.get("业务说明", "")
        if "港股" in business:
            result["total_count"] += 1
            result["business_types"][business] += 1
            
            amount = t.get("成交金额", 0)
            if "买入" in business:
                result["buy_amount"] += amount
            elif "卖出" in business:
                result["sell_amount"] += amount
            
            result["commission"] += t.get("总佣金", 0)
            result["stamp_tax"] += t.get("印花税", 0)
            
            name = t.get("证券名称", "")
            result["securities"][name] += 1
            
            date = t.get("交收日期", "")[:6]
            if len(date) == 6:
                result["time_dist"][date] += 1
    
    return result


def analyze_other(transactions):
    """分析其他业务"""
    result = {
        "total_count": 0,
        "business_types": defaultdict(int),
        "commission": 0,
        "stamp_tax": 0
    }
    
    for t in transactions:
        category = classify_transaction(t)
        if category == "其他业务":
            result["total_count"] += 1
            result["business_types"][t.get("业务说明", "")] += 1
            result["commission"] += t.get("总佣金", 0)
            result["stamp_tax"] += t.get("印花税", 0)
    
    return result


def format_currency(value):
    """格式化货币"""
    if value >= 0:
        return f"¥{value:,.2f}"
    else:
        return f"-¥{abs(value):,.2f}"


def generate_report(transactions):
    """生成报告"""
    a_stock = analyze_a_stock(transactions)
    fund = analyze_fund(transactions)
    hongkong = analyze_hongkong(transactions)
    other = analyze_other(transactions)
    
    dates = [t.get("交收日期", "") for t in transactions if t.get("交收日期", "")]
    min_date = min(dates) if dates else ""
    max_date = max(dates) if dates else ""
    
    lines = []
    lines.append("=" * 80)
    lines.append("[CHART] 交易记录分类统计分析报告")
    lines.append("=" * 80)
    lines.append("")
    lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"数据来源: 03001204327438_SecuritiesBalanceStatement.json")
    lines.append(f"总交易记录: {len(transactions)} 笔")
    lines.append(f"数据时间范围: {min_date} 至 {max_date}")
    lines.append("")
    
    # A股股票
    lines.append("=" * 80)
    lines.append("[UP] 第一部分：A股股票交易")
    lines.append("=" * 80)
    lines.append("")
    lines.append("【交易概况】")
    lines.append(f"  总交易笔数: {a_stock['total_count']} 笔")
    lines.append(f"  买入笔数: {a_stock['buy_count']} 笔")
    lines.append(f"  卖出笔数: {a_stock['sell_count']} 笔")
    lines.append("")
    lines.append("【资金统计】")
    lines.append(f"  总买入金额: {format_currency(a_stock['buy_amount'])}")
    lines.append(f"  总卖出金额: {format_currency(a_stock['sell_amount'])}")
    lines.append(f"  净买入金额: {format_currency(a_stock['buy_amount'] - a_stock['sell_amount'])}")
    lines.append("")
    lines.append("【费用统计】")
    lines.append(f"  佣金: {format_currency(a_stock['commission'])}")
    lines.append(f"  印花税: {format_currency(a_stock['stamp_tax'])}")
    lines.append(f"  过户费: {format_currency(a_stock['transfer_fee'])}")
    lines.append(f"  合计费用: {format_currency(a_stock['commission'] + a_stock['stamp_tax'] + a_stock['transfer_fee'])}")
    lines.append("")
    lines.append("【交易证券】")
    for name, count in sorted(a_stock["securities"].items(), key=lambda x: x[1], reverse=True)[:15]:
        lines.append(f"  {name}: {count}笔")
    lines.append("")
    lines.append("【时间分布】")
    for date, count in sorted(a_stock["time_dist"].items()):
        lines.append(f"  {date}: {count}笔")
    lines.append("")
    
    # 货币基金
    lines.append("=" * 80)
    lines.append("[MONEY] 第二部分：货币基金（海富通添益货币B）")
    lines.append("=" * 80)
    lines.append("")
    lines.append("【交易概况】")
    lines.append(f"  总交易笔数: {fund['total_count']} 笔")
    lines.append("")
    lines.append("【业务类型】")
    for business, count in sorted(fund["business_types"].items(), key=lambda x: x[1], reverse=True):
        lines.append(f"  {business}: {count}笔")
    lines.append("")
    lines.append("【资金统计】")
    lines.append(f"  基金红利: ¥0.00")
    lines.append(f"  基金赎回(入): {format_currency(fund['redemption_amount'])}")
    lines.append(f"  基金申购(出): {format_currency(fund['purchase_amount'])}")
    lines.append("")
    lines.append("【费用统计】")
    lines.append("  佣金: ¥0.00")
    lines.append("  印花税: ¥0.00")
    lines.append("  过户费: ¥0.00")
    lines.append("  合计费用: ¥0.00")
    lines.append("")
    lines.append("【时间分布】")
    for date, count in sorted(fund["time_dist"].items()):
        lines.append(f"  {date}: {count}笔")
    lines.append("")
    
    # 港股相关
    lines.append("=" * 80)
    lines.append("🌊 第三部分：港股相关")
    lines.append("=" * 80)
    lines.append("")
    lines.append("【交易概况】")
    lines.append(f"  总交易笔数: {hongkong['total_count']} 笔")
    lines.append("")
    lines.append("【业务类型】")
    for business, count in sorted(hongkong["business_types"].items(), key=lambda x: x[1], reverse=True):
        lines.append(f"  {business}: {count}笔")
    lines.append("")
    lines.append("【资金统计】")
    lines.append(f"  买入金额: {format_currency(hongkong['buy_amount'])}")
    lines.append(f"  卖出金额: {format_currency(hongkong['sell_amount'])}")
    lines.append("")
    lines.append("【费用统计】")
    lines.append(f"  佣金: {format_currency(hongkong['commission'])}")
    lines.append(f"  印花税: {format_currency(hongkong['stamp_tax'])}")
    lines.append(f"  过户费: ¥0.00")
    lines.append(f"  合计费用: {format_currency(hongkong['commission'] + hongkong['stamp_tax'])}")
    lines.append("")
    lines.append("【交易证券】")
    for name, count in sorted(hongkong["securities"].items(), key=lambda x: x[1], reverse=True):
        lines.append(f"  {name}: {count}笔")
    lines.append("")
    lines.append("【时间分布】")
    for date, count in sorted(hongkong["time_dist"].items()):
        lines.append(f"  {date}: {count}笔")
    lines.append("")
    
    # 其他业务
    lines.append("=" * 80)
    lines.append("[LIST] 第四部分：其他业务")
    lines.append("=" * 80)
    lines.append("")
    lines.append("【交易概况】")
    lines.append(f"  总交易笔数: {other['total_count']} 笔")
    lines.append("")
    lines.append("【业务类型】")
    for business, count in sorted(other["business_types"].items(), key=lambda x: x[1], reverse=True):
        lines.append(f"  {business}: {count}笔")
    lines.append("")
    lines.append("【费用统计】")
    lines.append(f"  佣金: {format_currency(other['commission'])}")
    lines.append(f"  印花税: {format_currency(other['stamp_tax'])}")
    lines.append(f"  过户费: ¥0.00")
    lines.append(f"  合计费用: {format_currency(other['commission'] + other['stamp_tax'])}")
    lines.append("")
    
    # 汇总
    lines.append("=" * 80)
    lines.append("[CHART] 汇总")
    lines.append("=" * 80)
    lines.append("")
    lines.append("【交易笔数汇总】")
    total = len(transactions)
    lines.append(f"  A股股票: {a_stock['total_count']}笔 ({(a_stock['total_count']/total*100):.1f}%)")
    lines.append(f"  货币基金: {fund['total_count']}笔 ({(fund['total_count']/total*100):.1f}%)")
    lines.append(f"  港股相关: {hongkong['total_count']}笔 ({(hongkong['total_count']/total*100):.1f}%)")
    lines.append(f"  其他业务: {other['total_count']}笔 ({(other['total_count']/total*100):.1f}%)")
    lines.append("")
    lines.append("【资金流向汇总】")
    lines.append(f"  A股股票净买入: {format_currency(a_stock['buy_amount'] - a_stock['sell_amount'])}")
    lines.append(f"  货币基金净申购: ¥0.00")
    lines.append(f"  港股相关净买入: {format_currency(hongkong['buy_amount'] - hongkong['sell_amount'])}")
    lines.append(f"  其他业务: ¥0.00")
    lines.append("")
    lines.append("【费用汇总】")
    total_fee = (a_stock['commission'] + a_stock['stamp_tax'] + a_stock['transfer_fee'] +
                  hongkong['commission'] + hongkong['stamp_tax'] +
                  other['commission'] + other['stamp_tax'])
    lines.append(f"  A股股票费用: {format_currency(a_stock['commission'] + a_stock['stamp_tax'] + a_stock['transfer_fee'])}")
    lines.append(f"  货币基金费用: ¥0.00")
    lines.append(f"  港股相关费用: {format_currency(hongkong['commission'] + hongkong['stamp_tax'])}")
    lines.append(f"  其他业务费用: {format_currency(other['commission'] + other['stamp_tax'])}")
    lines.append("  ----------------------------------------")
    lines.append(f"  总费用合计: {format_currency(total_fee)}")
    lines.append("")
    
    return "\n".join(lines)


def main():
    """主函数"""
    print("Loading data...")
    transactions = load_data()
    
    print("Generating report...")
    report = generate_report(transactions)
    
    print("Saving report...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(report)
    
    print(f"Report saved to: {OUTPUT_FILE}")
    print("\nPreview:")
    print("=" * 40)
    print(report[:2000])
    print("...")


if __name__ == "__main__":
    main()
