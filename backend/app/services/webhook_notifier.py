"""
ارسال واقعی اعلان‌ها به خارج از سیستم (Email/Slack) - تکمیل بخش ۴ پرامت.

هر سازمان می‌تواند یک webhook URL در Parameter ها (کلید notification_webhook_url)
تنظیم کند. این URL می‌تواند Slack Incoming Webhook، Microsoft Teams، یا هر سرویس
دیگری باشد که فرمت JSON با کلید "text" را می‌پذیرد (استاندارد de-facto اکثر ابزارها).
از urllib استاندارد پایتون استفاده می‌شود تا وابستگی جدیدی به requirements اضافه نشود.
"""

import json
import urllib.request
import urllib.error
from sqlalchemy.orm import Session

from app.models.planning import Parameter
from app.models.notification import Notification


def get_webhook_url(db: Session, org_id: str) -> str | None:
    param = db.query(Parameter).filter(Parameter.organization_id == org_id, Parameter.key == "notification_webhook_url").first()
    return param.value if param and param.value else None


def set_webhook_url(db: Session, org_id: str, url: str) -> None:
    param = db.query(Parameter).filter(Parameter.organization_id == org_id, Parameter.key == "notification_webhook_url").first()
    if param:
        param.value = url
    else:
        db.add(Parameter(organization_id=org_id, key="notification_webhook_url", value=url))
    db.commit()


def send_webhook(url: str, text: str, timeout: float = 5.0) -> bool:
    """ارسال یک پیام به webhook. در صورت خطا (شبکه/سرور مقصد)، False برمی‌گرداند اما exception پرتاب نمی‌کند."""
    try:
        payload = json.dumps({"text": text}).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
        return False


def dispatch_pending_critical_notifications(db: Session, org_id: str, only_notification_ids: list[str] | None = None) -> dict:
    """
    اعلان‌های critical ارسال‌نشده را به webhook سازمان می‌فرستد (اگر تنظیم شده باشد).
    بعد از هر MRP Run فراخوانی می‌شود؛ اگر webhook تنظیم نشده باشد، بی‌صدا رد می‌شود.
    """
    webhook_url = get_webhook_url(db, org_id)
    if not webhook_url:
        return {"sent": 0, "reason": "no_webhook_configured"}

    query = db.query(Notification).filter(
        Notification.organization_id == org_id, Notification.severity == "critical", Notification.is_read == False  # noqa: E712
    )
    if only_notification_ids:
        query = query.filter(Notification.id.in_(only_notification_ids))

    notifications = query.all()
    sent_count = 0
    for n in notifications:
        ok = send_webhook(webhook_url, f"[{n.category}] {n.message}")
        if ok:
            sent_count += 1

    return {"sent": sent_count, "total_critical": len(notifications)}
