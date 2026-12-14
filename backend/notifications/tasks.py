from celery import shared_task  # type: ignore[import-untyped]

from .reminders import queue_due_reminders
from .worker import dispatch_notifications


@shared_task(name="notifications.dispatch")  # type: ignore[untyped-decorator]
def dispatch_pending() -> int:
    return dispatch_notifications()


@shared_task(name="notifications.remind_due")  # type: ignore[untyped-decorator]
def remind_due() -> None:
    queue_due_reminders()
