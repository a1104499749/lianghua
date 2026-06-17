"""
预警引擎（v2.7 DDD domains/alert/engine.py）

v2 plan §2.3: alert 边界上下文的规则引擎。
- 管理预警规则 CRUD
- 定时轮询评估所有启用的规则
- 触发后通知
"""
import json
import logging
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional

from .evaluator import AlertEvaluator
from .notifier import AlertNotifier

logger = logging.getLogger(__name__)


class AlertEngine:
    """预警引擎 - 规则管理 + 定时评估"""

    def __init__(self, data_cache, futu_client_getter=None, poll_interval: int = 60,
                 notifier: Optional[AlertNotifier] = None):
        """
        Args:
            data_cache: DataCache 实例
            futu_client_getter: 获取 FutuClient 的函数（用于拉取最新数据）
            poll_interval: 轮询间隔（秒）
            notifier: 预警通知器（可选，未提供则创建默认实例）
        """
        self.cache = data_cache
        self.get_client = futu_client_getter
        self.evaluator = AlertEvaluator()
        self.notifier = notifier or AlertNotifier()
        self.poll_interval = poll_interval
        self._running = False
        self._thread = None
        self._lock = threading.Lock()

    # ===== 规则 CRUD =====

    def create_rule(self, rule_data: Dict) -> Dict:
        """创建预警规则"""
        code = rule_data.get('code', '')
        name = rule_data.get('name', f'规则_{code}')
        period = rule_data.get('period', 'day')
        conditions = rule_data.get('conditions', [])
        logic = rule_data.get('logic', 'AND')
        enabled = rule_data.get('enabled', True)

        if not code:
            return {'error': '股票代码不能为空'}
        if not conditions:
            return {'error': '至少需要一个条件'}

        # 存储到数据库
        rule_id = self.cache.save_alert_rule(
            code=code,
            name=name,
            period=period,
            conditions=json.dumps(conditions, ensure_ascii=False),
            logic=logic,
            enabled=1 if enabled else 0
        )

        logger.info(f"Created alert rule #{rule_id}: {name} for {code}")
        return {'rule_id': str(rule_id), 'name': name, 'code': code}

    def get_rules(self, code: str = None) -> List[Dict]:
        """获取预警规则列表"""
        df = self.cache.get_alert_rules(code)
        if df.empty:
            return []

        rules = []
        for _, row in df.iterrows():
            rule = {
                'id': str(row['id']),
                'code': row['code'],
                'name': row['name'],
                'period': row['period'],
                'conditions': json.loads(row['conditions']) if isinstance(row['conditions'], str) else row['conditions'],
                'logic': row['logic'],
                'enabled': bool(row['enabled']),
                'created_at': row.get('created_at', ''),
            }
            rules.append(rule)
        return rules

    def delete_rule(self, rule_id: str) -> Dict:
        """删除预警规则"""
        try:
            self.cache.delete_alert_rule(int(rule_id))
            return {'status': 'deleted', 'rule_id': rule_id}
        except Exception as e:
            return {'error': str(e)}

    def toggle_rule(self, rule_id: str) -> Dict:
        """切换规则启用/禁用"""
        try:
            new_state = self.cache.toggle_alert_rule(int(rule_id))
            return {'rule_id': rule_id, 'enabled': bool(new_state)}
        except Exception as e:
            return {'error': str(e)}

    def get_alert_history(self, code: str = None, limit: int = 100) -> List[Dict]:
        """获取预警触发历史"""
        df = self.cache.get_alert_logs(code, limit)
        if df.empty:
            return []

        logs = []
        for _, row in df.iterrows():
            logs.append({
                'id': str(row['id']),
                'rule_id': str(row['rule_id']),
                'rule_name': row.get('rule_name', ''),
                'code': row['code'],
                'trigger_time': row['trigger_time'],
                'trigger_data': json.loads(row['trigger_data']) if isinstance(row.get('trigger_data'), str) else {},
            })
        return logs

    # ===== 轮询评估 =====

    def start_polling(self):
        """启动后台轮询线程"""
        with self._lock:
            if self._running:
                logger.warning("Alert polling already running")
                return
            self._running = True
            self._thread = threading.Thread(target=self._poll_loop, daemon=True)
            self._thread.start()
            logger.info(f"Alert polling started (interval={self.poll_interval}s)")

    def stop_polling(self):
        """停止轮询"""
        with self._lock:
            self._running = False
        if self._thread:
            self._thread.join(timeout=5)
            self._thread = None
        logger.info("Alert polling stopped")

    def _poll_loop(self):
        """轮询主循环"""
        import time
        while self._running:
            try:
                self._evaluate_all_rules()
            except Exception as e:
                logger.error(f"Alert poll error: {e}")
            time.sleep(self.poll_interval)

    def _evaluate_all_rules(self):
        """评估所有启用的规则"""
        rules = self.get_rules()
        enabled_rules = [r for r in rules if r['enabled']]

        if not enabled_rules:
            return

        logger.debug(f"Evaluating {len(enabled_rules)} alert rules...")

        for rule in enabled_rules:
            try:
                self._evaluate_single_rule(rule)
            except Exception as e:
                logger.error(f"Evaluate rule {rule['id']} error: {e}")

    def _evaluate_single_rule(self, rule: Dict):
        """评估单条规则"""
        code = rule['code']
        period = rule.get('period', 'day')
        conditions = rule.get('conditions', [])
        logic = rule.get('logic', 'AND')

        # 获取K线数据
        kl_map = {
            "1m": "K_1M", "3m": "K_3M", "5m": "K_5M", "10m": "K_10M",
            "15m": "K_15M", "30m": "K_30M", "60m": "K_60M", "120m": "K_120M",
            "day": "K_DAY", "week": "K_WEEK", "month": "K_MON",
            "quarter": "K_QUARTER", "year": "K_YEAR",
        }
        ktype = kl_map.get(period, "K_DAY")

        df = self.cache.get_cached_kline(code, ktype)

        # 如果缓存为空，尝试从 API 拉取
        if df.empty and self.get_client:
            try:
                client = self.get_client()
                from datetime import timedelta
                start = (datetime.now() - timedelta(days=180)).strftime('%Y-%m-%d')
                end = datetime.now().strftime('%Y-%m-%d')
                ok, fresh_df = client.get_history_kline(code, start=start, end=end, ktype=ktype)
                if ok and not fresh_df.empty:
                    self.cache.save_kline(code, ktype, fresh_df)
                    df = self.cache.get_cached_kline(code, ktype)
            except Exception as e:
                logger.warning(f"Fetch kline for alert {code}: {e}")

        if df.empty:
            return

        # 评估条件
        result = self.evaluator.evaluate_rule(df, conditions, logic)

        if result['triggered']:
            # 记录触发日志
            trigger_data = {
                'conditions': result['details'],
                'latest_close': float(df['close'].iloc[-1]) if 'close' in df.columns else None,
                'latest_time': str(df['time_key'].iloc[-1]) if 'time_key' in df.columns else None,
            }

            self.cache.save_alert_log(
                rule_id=int(rule['id']),
                rule_name=rule.get('name', ''),
                code=code,
                trigger_data=json.dumps(trigger_data, ensure_ascii=False, default=str)
            )

            # WebSocket 推送
            self.notifier.notify_alert(
                code=code,
                rule_name=rule.get('name', ''),
                rule_id=rule['id'],
                trigger_data=trigger_data
            )

            logger.info(f"Alert triggered: {rule['name']} for {code}")

    # ===== 手动触发评估 =====

    def evaluate_now(self, code: str = None) -> List[Dict]:
        """手动触发一次评估（不等轮询）"""
        rules = self.get_rules(code)
        enabled_rules = [r for r in rules if r['enabled']]
        results = []

        for rule in enabled_rules:
            try:
                self._evaluate_single_rule(rule)
                results.append({'rule_id': rule['id'], 'status': 'evaluated'})
            except Exception as e:
                results.append({'rule_id': rule['id'], 'status': 'error', 'error': str(e)})

        return results
