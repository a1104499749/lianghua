#!/usr/bin/env python3
"""
股票交易统计分析脚本
======================
功能：
1. 按年统计对账单
2. 历史总对账单
3. 交易概况统计
4. 资金统计
5. 费用统计
6. 交易证券分析
7. 时间分布
8. 收益率计算
9. 收益排名
"""

import json
import os
from pathlib import Path
from collections import defaultdict
from datetime import datetime

# ============ 路径配置 ============
SCRIPT_DIR = Path(__file__).parent.resolve()
BALANCE_FILE = SCRIPT_DIR / "03001204327438_SecuritiesBalanceStatement.json"
HOLDING_FILE = SCRIPT_DIR / "03001204327438_ProofOfStake.json"


def load_data():
    """加载交易记录和持仓数据"""
    with open(BALANCE_FILE, "r", encoding="utf-8") as f:
        transactions = json.load(f)
    
    with open(HOLDING_FILE, "r", encoding="utf-8") as f:
        holdings = json.load(f)
    
    return transactions, holdings


def format_currency(value):
    """格式化货币金额"""
    if value >= 0:
        return f"¥{value:,.2f}"
    else:
        return f"-¥{abs(value):,.2f}"


def analyze_yearly(transactions):
    """按年统计"""
    yearly_stats = defaultdict(lambda: {
        'buy_count': 0,
        'sell_count': 0,
        'buy_amount': 0,
        'sell_amount': 0,
        'total_fee': 0,
        'transactions': []
    })
    
    for t in transactions:
        date = t.get('交收日期', '')
        if len(date) >= 4:
            year = date[:4]
            yearly_stats[year]['transactions'].append(t)
            
            business = t.get('业务说明', '')
            amount = t.get('成交金额', 0)
            
            if '买入' in business:
                yearly_stats[year]['buy_count'] += 1
                yearly_stats[year]['buy_amount'] += amount
            elif '卖出' in business:
                yearly_stats[year]['sell_count'] += 1
                yearly_stats[year]['sell_amount'] += amount
            
            yearly_stats[year]['total_fee'] += t.get('总佣金', 0) + t.get('印花税', 0) + t.get('过户费', 0)
    
    return dict(sorted(yearly_stats.items()))


def analyze_transaction_summary(transactions):
    """交易概况统计"""
    summary = {
        'total_transactions': len(transactions),
        'buy_count': 0,
        'sell_count': 0,
        'fund_count': 0,
        'buy_amount': 0,
        'sell_amount': 0,
        'fund_amount': 0
    }
    
    for t in transactions:
        business = t.get('业务说明', '')
        amount = t.get('成交金额', 0)
        
        if '买入' in business:
            summary['buy_count'] += 1
            summary['buy_amount'] += amount
        elif '卖出' in business:
            summary['sell_count'] += 1
            summary['sell_amount'] += amount
        elif '基金' in business:
            summary['fund_count'] += 1
            summary['fund_amount'] += abs(amount)
    
    return summary


def analyze_fee_statistics(transactions):
    """费用统计"""
    fees = {
        'total_commission': 0,
        'total_stamp_tax': 0,
        'total_transfer_fee': 0,
        'total_other_fee': 0,
        'grand_total': 0
    }
    
    for t in transactions:
        fees['total_commission'] += t.get('总佣金', 0)
        fees['total_stamp_tax'] += t.get('印花税', 0)
        fees['total_transfer_fee'] += t.get('过户费', 0)
        fees['total_other_fee'] += t.get('其他费', 0)
    
    fees['grand_total'] = sum(fees.values())
    return fees


def analyze_securities(transactions):
    """交易证券分析"""
    securities = defaultdict(lambda: {
        'buy_count': 0,
        'sell_count': 0,
        'buy_amount': 0,
        'sell_amount': 0,
        'code': ''
    })
    
    for t in transactions:
        name = t.get('证券名称', '')
        code = t.get('证券代码', '')
        business = t.get('业务说明', '')
        amount = t.get('成交金额', 0)
        
        if name:
            securities[name]['code'] = code
            if '买入' in business:
                securities[name]['buy_count'] += 1
                securities[name]['buy_amount'] += amount
            elif '卖出' in business:
                securities[name]['sell_count'] += 1
                securities[name]['sell_amount'] += amount
    
    # 按交易金额排序
    sorted_securities = sorted(securities.items(), key=lambda x: x[1]['buy_amount'] + x[1]['sell_amount'], reverse=True)
    return dict(sorted_securities)


def analyze_time_distribution(transactions):
    """时间分布统计"""
    monthly = defaultdict(int)
    weekday = defaultdict(int)
    
    weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
    
    for t in transactions:
        date = t.get('交收日期', '')
        if len(date) >= 6:
            month = date[:6]
            monthly[month] += 1
            
            try:
                dt = datetime.strptime(date, '%Y%m%d')
                weekday[weekdays[dt.weekday()]] += 1
            except:
                pass
    
    return dict(sorted(monthly.items())), dict(sorted(weekday.items(), key=lambda x: weekdays.index(x[0])))


def analyze_holding_profit(holdings):
    """持仓收益分析"""
    profit_list = []
    
    for h in holdings:
        name = h.get('证券名称', '')
        if name and name != '证券名称':  # 排除表头
            profit = {
                'name': name,
                'code': h.get('证券代码', ''),
                'quantity': h.get('股份余额', 0),
                'cost': h.get('买入成本', 0),
                'current_price': h.get('最新价', 0),
                'market_value': h.get('市值', 0),
                'profit': h.get('浮盈浮亏', 0)
            }
            
            if profit['cost'] > 0:
                profit['profit_rate'] = (profit['profit'] / profit['cost']) * 100
            else:
                profit['profit_rate'] = 0
            
            profit_list.append(profit)
    
    # 按收益排序
    profit_list.sort(key=lambda x: x['profit'], reverse=True)
    return profit_list


def analyze_cash_flow(transactions):
    """资金流分析"""
    cash_flow = defaultdict(float)
    
    for t in transactions:
        date = t.get('交收日期', '')
        if len(date) >= 8:
            amount = t.get('资金发生数', 0)
            cash_flow[date] += amount
    
    # 计算累计资金
    cumulative = []
    total = 0
    for date in sorted(cash_flow.keys()):
        total += cash_flow[date]
        cumulative.append({'date': date, 'amount': total})
    
    return cumulative, cash_flow


def generate_report(transactions, holdings):
    """生成完整报告"""
    print("=" * 80)
    print("[CHART] 股票交易统计分析报告")
    print("=" * 80)
    
    # 1. 交易概况
    print("\n" + "=" * 60)
    print("[UP] 交易概况")
    print("=" * 60)
    summary = analyze_transaction_summary(transactions)
    print(f"  总交易笔数: {summary['total_transactions']:,}")
    print(f"  买入交易: {summary['buy_count']:,} 笔, 金额 {format_currency(summary['buy_amount'])}")
    print(f"  卖出交易: {summary['sell_count']:,} 笔, 金额 {format_currency(summary['sell_amount'])}")
    print(f"  基金交易: {summary['fund_count']:,} 笔, 金额 {format_currency(summary['fund_amount'])}")
    print(f"  交易活跃度: {summary['buy_count'] + summary['sell_count']} 笔股票交易")
    
    # 2. 资金统计
    print("\n" + "=" * 60)
    print("[MONEY] 资金统计")
    print("=" * 60)
    net_inflow = summary['buy_amount'] - summary['sell_amount']
    print(f"  总买入金额: {format_currency(summary['buy_amount'])}")
    print(f"  总卖出金额: {format_currency(summary['sell_amount'])}")
    print(f"  净投入资金: {format_currency(net_inflow)}")
    
    # 计算持仓市值
    total_market_value = sum(h.get('市值', 0) for h in holdings if h.get('市值', 0) > 0)
    print(f"  当前持仓市值: {format_currency(total_market_value)}")
    
    # 3. 费用统计
    print("\n" + "=" * 60)
    print("💸 费用统计")
    print("=" * 60)
    fees = analyze_fee_statistics(transactions)
    print(f"  总佣金: {format_currency(fees['total_commission'])}")
    print(f"  印花税: {format_currency(fees['total_stamp_tax'])}")
    print(f"  过户费: {format_currency(fees['total_transfer_fee'])}")
    print(f"  其他费用: {format_currency(fees['total_other_fee'])}")
    print(f"  ───────────────────────────────")
    print(f"  费用总计: {format_currency(fees['grand_total'])}")
    
    # 4. 按年统计
    print("\n" + "=" * 60)
    print("📅 按年统计")
    print("=" * 60)
    yearly = analyze_yearly(transactions)
    for year, stats in yearly.items():
        print(f"\n  📆 {year}年")
        print(f"     ├─ 买入: {stats['buy_count']}笔, {format_currency(stats['buy_amount'])}")
        print(f"     ├─ 卖出: {stats['sell_count']}笔, {format_currency(stats['sell_amount'])}")
        print(f"     └─ 费用: {format_currency(stats['total_fee'])}")
    
    # 5. 交易证券排名
    print("\n" + "=" * 60)
    print("[CHART] 交易证券排名 (按交易金额)")
    print("=" * 60)
    securities = analyze_securities(transactions)
    print(f"  共交易 {len(securities)} 种证券")
    print("  ┌────────────────────┬──────┬──────┬──────────┬──────────┐")
    print("  │ 证券名称           │ 买入 │ 卖出 │ 买入金额  │ 卖出金额  │")
    print("  ├────────────────────┼──────┼──────┼──────────┼──────────┤")
    
    for i, (name, data) in enumerate(list(securities.items())[:10], 1):
        print(f"  │ {name:<18} │ {data['buy_count']:4d} │ {data['sell_count']:4d} │ {format_currency(data['buy_amount']):>10} │ {format_currency(data['sell_amount']):>10} │")
    
    print("  └────────────────────┴──────┴──────┴──────────┴──────────┘")
    
    # 6. 持仓收益排名
    print("\n" + "=" * 60)
    print("🏆 持仓收益排名")
    print("=" * 60)
    profit_list = analyze_holding_profit(holdings)
    
    if profit_list:
        total_profit = sum(p['profit'] for p in profit_list)
        total_cost = sum(p['cost'] for p in profit_list)
        overall_rate = (total_profit / total_cost) * 100 if total_cost > 0 else 0
        
        print(f"  持仓数量: {len(profit_list)} 只")
        print(f"  持仓总市值: {format_currency(total_market_value)}")
        print(f"  持仓总成本: {format_currency(total_cost)}")
        print(f"  总浮盈浮亏: {format_currency(total_profit)} ({overall_rate:+.2f}%)")
        print()
        
        print("  ┌────────────────────┬──────┬──────────┬──────────┬────────┐")
        print("  │ 证券名称           │ 持仓 │    成本  │    市值  │ 收益率 │")
        print("  ├────────────────────┼──────┼──────────┼──────────┼────────┤")
        
        for p in profit_list:
            rate_color = '+' if p['profit_rate'] >= 0 else ''
            print(f"  │ {p['name']:<18} │ {int(p['quantity']):4d} │ {format_currency(p['cost']):>10} │ {format_currency(p['market_value']):>10} │ {rate_color}{p['profit_rate']:+.2f}% │")
        
        print("  └────────────────────┴──────┴──────────┴──────────┴────────┘")
    else:
        print("  暂无持仓数据")
    
    # 7. 时间分布
    print("\n" + "=" * 60)
    print("⏰ 时间分布")
    print("=" * 60)
    monthly, weekday = analyze_time_distribution(transactions)
    
    print("  每月交易分布:")
    for month, count in monthly.items():
        print(f"    {month[:4]}年{month[4:]}月: {count}笔")
    
    print("\n  每周交易分布:")
    for day, count in weekday.items():
        print(f"    {day}: {count}笔")
    
    print("\n" + "=" * 80)
    print("🎉 统计报告生成完成！")
    print("=" * 80)


def export_report(transactions, holdings):
    """导出报告到文件"""
    report = {
        'generated_at': datetime.now().isoformat(),
        'summary': analyze_transaction_summary(transactions),
        'fees': analyze_fee_statistics(transactions),
        'yearly': analyze_yearly(transactions),
        'securities': analyze_securities(transactions),
        'holdings': analyze_holding_profit(holdings),
        'monthly_distribution': analyze_time_distribution(transactions)[0],
        'weekday_distribution': analyze_time_distribution(transactions)[1]
    }
    
    output_file = SCRIPT_DIR / "交易统计报告.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f"\n[FILE] 报告已导出到: {output_file}")


def main():
    """主函数"""
    print("Loading data...")
    transactions, holdings = load_data()
    
    print(f"Loaded {len(transactions)} transactions and {len(holdings)} holdings")
    
    generate_report(transactions, holdings)
    export_report(transactions, holdings)


if __name__ == "__main__":
    main()
