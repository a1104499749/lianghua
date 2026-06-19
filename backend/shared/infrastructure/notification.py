"""
通知基础设施（v2 DDD shared/infrastructure/notification.py）

v2 plan §2.6: 邮件用 stdlib smtplib（不引入 aiosmtplib）。
本地化部署 + 无账号，SMTP 仅用于本地调试（mailhog）。
浏览器通知走 BFF（前端 WS 推送）。
"""
from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional, List

logger = logging.getLogger(__name__)


class EmailNotifier:
    """邮件通知器（stdlib smtplib，同步）"""

    def __init__(
        self,
        smtp_host: str = "127.0.0.1",
        smtp_port: int = 1025,
        from_addr: str = "noreply@lianghua.local",
    ):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.from_addr = from_addr

    def send(
        self,
        to_addrs: List[str],
        subject: str,
        body: str,
        html: bool = False,
    ) -> bool:
        """发送邮件（同步，失败返回 False 不抛异常）"""
        if not to_addrs:
            return False
        msg = MIMEMultipart("alternative")
        msg["From"] = self.from_addr
        msg["To"] = ", ".join(to_addrs)
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html" if html else "plain", "utf-8"))
        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as server:
                server.sendmail(self.from_addr, to_addrs, msg.as_string())
            logger.info("email sent: subject=%s to=%s", subject, to_addrs)
            return True
        except Exception as e:
            logger.warning("email send failed: %s (subject=%s)", e, subject)
            return False


class BrowserNotifier:
    """浏览器通知 BFF（通过 WebSocket 推送）"""

    def __init__(self, ws_broadcaster=None):
        self._broadcaster = ws_broadcaster

    def send(self, _user_id: str, title: str, body: str, severity: str = "info") -> bool:
        """推送浏览器通知（通过 WS broadcaster）"""
        if self._broadcaster is None:
            logger.debug("browser notifier: no broadcaster, skip (title=%s)", title)
            return False
        payload = {
            "type": "notification",
            "title": title,
            "body": body,
            "severity": severity,
        }
        try:
            self._broadcaster.broadcast(payload)
            return True
        except Exception as e:
            logger.warning("browser notify failed: %s", e)
            return False


# 单例（默认配置，可被 deps.py 覆盖）
_default_email: Optional[EmailNotifier] = None
_default_browser: Optional[BrowserNotifier] = None


def get_email_notifier() -> EmailNotifier:
    global _default_email
    if _default_email is None:
        try:
            from config.settings import settings
            host = getattr(settings, "SMTP_HOST", "127.0.0.1")
            port = getattr(settings, "SMTP_PORT", 1025)
            from_addr = getattr(settings, "SMTP_FROM", "noreply@lianghua.local")
        except Exception:
            host, port, from_addr = "127.0.0.1", 1025, "noreply@lianghua.local"
        _default_email = EmailNotifier(host, port, from_addr)
    return _default_email


def get_browser_notifier() -> BrowserNotifier:
    global _default_browser
    if _default_browser is None:
        _default_browser = BrowserNotifier()
    return _default_browser
