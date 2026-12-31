from celery import shared_task
from django.utils import timezone

from notifications.events import deadlines, drain


@shared_task(ignore_result=True)
def process_inbox():
    return drain()


@shared_task(ignore_result=True)
def assessment_deadlines():
    deadlines(timezone.now())
