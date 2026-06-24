import sqlite3
import random
from datetime import datetime, timedelta

DB_PATH = 'backend/data/quant_cache.db'

STOCKS = [
    ('SZ.000725', '京东方A', 4.50),
    ('SH.600000', '浦发银行', 8.20),
    ('SH.600519', '贵州茅台', 1680.00),
    ('SZ.000001', '平安银行', 11.50),
    ('SZ.300750', '宁德时代', 210.00),
    ('HK.00700', '腾讯控股', 380.00),
    ('SH.600905', '三峡能源', 5.80),
    ('SH.601138', '工业富联', 18.50),
    ('SZ.002050', '三花智控', 22.00),
    ('SZ.002594', '比亚迪', 265.00),
    ('SZ.300059', '东方财富', 16.50),
]

PERIODS = ['K_DAY', 'K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR', 'K_1M', 'K_3M', 'K_5M', 'K_10M', 'K_15M', 'K_30M', 'K_60M', 'K_120M']
ADJUST_TYPES = ['NONE', 'QFQ', 'HFQ']

TODAY = datetime(2026, 6, 24)

def last_business_day(dt):
    d = dt
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d

def gen_daily_dates(n, end_date):
    dates = []
    d = end_date
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d)
        d -= timedelta(days=1)
    dates.reverse()
    return dates

def gen_weekly_dates(n, end_date):
    dates = []
    d = end_date
    while len(dates) < n:
        if d.weekday() == 4:
            dates.append(d)
        d -= timedelta(days=1)
    dates.reverse()
    return dates

def gen_monthly_dates(n, end_date):
    dates = []
    d = end_date
    while len(dates) < n:
        next_month = d.replace(day=28) + timedelta(days=4)
        if next_month.month != d.month:
            dates.append(last_business_day(d))
        d -= timedelta(days=1)
    dates.reverse()
    return dates[-n:]

def gen_quarterly_dates(n, end_date):
    dates = []
    d = end_date
    while len(dates) < n:
        if d.month in (3, 6, 9, 12):
            next_month = d.replace(day=28) + timedelta(days=4)
            if next_month.month != d.month:
                dates.append(last_business_day(d))
        d -= timedelta(days=1)
    dates.reverse()
    return dates[-n:]

def gen_yearly_dates(n, end_date):
    dates = []
    d = end_date
    while len(dates) < n:
        if d.month == 12:
            next_month = d.replace(day=28) + timedelta(days=4)
            if next_month.month != d.month:
                dates.append(last_business_day(d))
        d -= timedelta(days=1)
    dates.reverse()
    return dates[-n:]

def gen_intraday_dates(n, end_date, freq_min):
    dates = []
    d = end_date.replace(hour=15, minute=0, second=0, microsecond=0)
    while len(dates) < n:
        d -= timedelta(minutes=freq_min)
        if d.weekday() >= 5:
            continue
        hour, minute = d.hour, d.minute
        if hour == 11 and minute >= 30:
            continue
        if hour == 12:
            continue
        if hour < 9 or (hour == 9 and minute < 30):
            continue
        if hour >= 15:
            continue
        dates.append(d)
    dates.reverse()
    return dates

INTRADAY_FREQ = {
    'K_1M': 1, 'K_3M': 3, 'K_5M': 5, 'K_10M': 10,
    'K_15M': 15, 'K_30M': 30, 'K_60M': 60, 'K_120M': 120,
}

def gen_kline(n, start_price, period):
    rows = []
    price = start_price

    if period == 'K_DAY':
        dates = gen_daily_dates(n, TODAY)
        date_fmt = '%Y-%m-%d'
        vol_range = (50000000, 500000000)
        price_vol = 0.02
    elif period == 'K_WEEK':
        dates = gen_weekly_dates(n, TODAY)
        date_fmt = '%Y-%m-%d'
        vol_range = (200000000, 2000000000)
        price_vol = 0.03
    elif period == 'K_MON':
        dates = gen_monthly_dates(n, TODAY)
        date_fmt = '%Y-%m-%d'
        vol_range = (500000000, 5000000000)
        price_vol = 0.06
    elif period == 'K_QUARTER':
        dates = gen_quarterly_dates(n, TODAY)
        date_fmt = '%Y-%m-%d'
        vol_range = (1000000000, 10000000000)
        price_vol = 0.10
    elif period == 'K_YEAR':
        dates = gen_yearly_dates(n, TODAY)
        date_fmt = '%Y-%m-%d'
        vol_range = (2000000000, 20000000000)
        price_vol = 0.20
    elif period in INTRADAY_FREQ:
        mfreq = INTRADAY_FREQ[period]
        dates = gen_intraday_dates(n, TODAY, mfreq)
        date_fmt = '%Y-%m-%dT%H:%M:%S'
        vol_range = (1000000, 20000000)
        price_vol = 0.005
    else:
        return rows

    for dt in dates:
        o = price * (1 + random.uniform(-price_vol, price_vol))
        c = o * (1 + random.uniform(-price_vol*1.5, price_vol*1.5))
        h = max(o, c) * (1 + random.uniform(0, price_vol*0.5))
        l = min(o, c) * (1 - random.uniform(0, price_vol*0.5))
        vol = random.randint(*vol_range)
        turnover = vol * ((o + c) / 2)
        rows.append((dt.strftime(date_fmt), round(o, 2), round(h, 2), round(l, 2), round(c, 2), vol, round(turnover, 2)))
        price = c
    return rows

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute('DELETE FROM kline')

total = 0
for code, name, base_price in STOCKS:
    for period in PERIODS:
        for adjust in ADJUST_TYPES:
            if period == 'K_DAY':
                count = 500
            elif period == 'K_WEEK':
                count = 200
            elif period == 'K_MON':
                count = 120
            elif period in ('K_QUARTER', 'K_YEAR'):
                count = 50
            else:
                count = 300
            rows = gen_kline(count, base_price, period)
            for row in rows:
                cur.execute(
                    'INSERT OR REPLACE INTO kline (code, kline_type, time_key, open, high, low, close, volume, turnover, adjust_type) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (code, period, row[0], row[1], row[2], row[3], row[4], row[5], row[6], adjust)
                )
                total += 1

conn.commit()

cur.execute('SELECT kline_type, COUNT(*) FROM kline WHERE code="SZ.000725" AND adjust_type="NONE" GROUP BY kline_type')
for r in cur.fetchall():
    print(r)
print(f'\nTotal rows: {total}')
conn.close()
