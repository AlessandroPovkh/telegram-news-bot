from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, List, Optional, Sequence, Tuple

from telegram_news_bot.models import Candidate, ContentCategory, Score


GEAR_SCORE_PENALTY = 8


@dataclass(frozen=True)
class ScheduledItem:
    candidate: Candidate
    score: Score


def daily_slots(
    day: date,
    start_hour: int,
    end_hour: int,
    minimum: int,
    maximum: int,
) -> List[datetime]:
    if maximum < minimum:
        raise ValueError("maximum must be greater than or equal to minimum")
    if not 0 <= start_hour <= 23 or not 0 <= end_hour <= 23:
        raise ValueError("hours must be between 0 and 23")
    if end_hour <= start_hour:
        raise ValueError("end_hour must be after start_hour")

    count = maximum
    window_minutes = (end_hour - start_hour) * 60
    slots = []
    for index in range(count):
        if count == 1:
            minute_offset = 0
        else:
            minute_offset = round(index * window_minutes / (count - 1))
        hour = start_hour + minute_offset // 60
        minute = minute_offset % 60
        slots.append(datetime.combine(day, time(hour=hour, minute=minute)))
    return slots


def due_post_allowance(
    now: datetime,
    start_hour: int,
    end_hour: int,
    daily_max: int,
    already_published: int,
    last_published_at: Optional[datetime] = None,
    minimum_spacing_minutes: int = 60,
) -> int:
    if daily_max <= 0:
        return 0
    if (
        last_published_at is not None
        and minimum_spacing_minutes > 0
        and _as_utc(now) - _as_utc(last_published_at) < timedelta(minutes=minimum_spacing_minutes)
    ):
        return 0
    slots = daily_slots(
        now.date(),
        start_hour=start_hour,
        end_hour=end_hour,
        minimum=daily_max,
        maximum=daily_max,
    )
    if now.tzinfo is not None:
        slots = [slot.replace(tzinfo=now.tzinfo) for slot in slots]
    due_slots = [slot for slot in slots if slot <= now]
    if not due_slots:
        return 0
    if (
        minimum_spacing_minutes > 0
        and _as_utc(now) - _as_utc(due_slots[-1]) >= timedelta(minutes=minimum_spacing_minutes)
    ):
        return 0
    due_count = len(due_slots)
    return min(1, max(0, due_count - already_published))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def choose_daily_posts(
    candidates: Iterable[Tuple[Candidate, Score]],
    maximum: int,
) -> List[ScheduledItem]:
    publishable = [
        ScheduledItem(candidate=candidate, score=score)
        for candidate, score in candidates
        if score.priority == "publish"
    ]
    publishable.sort(key=lambda item: item.score.total, reverse=True)
    return publishable[:maximum]


def choose_balanced_daily_posts(
    candidates: Iterable[Tuple[Candidate, Score]],
    maximum: int,
) -> List[ScheduledItem]:
    publishable = [
        ScheduledItem(candidate=candidate, score=score)
        for candidate, score in candidates
        if score.priority == "publish"
    ]
    publishable.sort(key=_balanced_sort_key, reverse=True)
    return publishable[:maximum]


def _balanced_sort_key(item: ScheduledItem) -> int:
    penalty = GEAR_SCORE_PENALTY if item.candidate.category == ContentCategory.GEAR else 0
    return item.score.total - penalty


def review_items(candidates: Sequence[Tuple[Candidate, Score]]) -> List[ScheduledItem]:
    return [
        ScheduledItem(candidate=candidate, score=score)
        for candidate, score in candidates
        if score.priority == "review"
    ]
