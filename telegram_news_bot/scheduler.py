from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Iterable, List, Sequence, Tuple

from telegram_news_bot.models import Candidate, Score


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
) -> int:
    if daily_max <= 0:
        return 0
    slots = daily_slots(
        now.date(),
        start_hour=start_hour,
        end_hour=end_hour,
        minimum=daily_max,
        maximum=daily_max,
    )
    due_count = sum(1 for slot in slots if slot <= now)
    return max(0, due_count - already_published)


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


def review_items(candidates: Sequence[Tuple[Candidate, Score]]) -> List[ScheduledItem]:
    return [
        ScheduledItem(candidate=candidate, score=score)
        for candidate, score in candidates
        if score.priority == "review"
    ]
