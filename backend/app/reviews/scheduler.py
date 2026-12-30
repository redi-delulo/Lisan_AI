"""Spaced repetition for word review cards: the SM-2 method (as in Anki and SuperMemo), with four answers.

- again: forgotten. The card comes back in 10 minutes, its ease drops, and the run of correct answers starts over.
- hard:  remembered with effort. A little longer than last time (×1.2), and the ease drops a little.
- good:  remembered. 1 day, then 3 days, then the last interval × the card's ease (2.5 at the start).
- easy:  remembered at once. 4 days the first time, then × ease × 1.3, and the ease rises.

Ease never goes below 1.3. No interval is longer than a year. A card is "learned" once its interval reaches 21 days.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

Grade = Literal["again", "hard", "good", "easy"]
MIN_EASE = 1.3
MAX_DAYS = 365.0
LEARNED_DAYS = 21.0
AGAIN_MINUTES = 10


@dataclass
class State:
    ease: float
    interval_days: float
    reps: int
    lapses: int


def next_state(s: State, grade: Grade) -> State:
    ease, interval, reps, lapses = s.ease, s.interval_days, s.reps, s.lapses
    if grade == "again":
        return State(max(MIN_EASE, ease - 0.2), 0.0, 0, lapses + 1)
    if grade == "hard":
        interval = 1.0 if interval < 1 else interval * 1.2
        ease = max(MIN_EASE, ease - 0.15)
    elif grade == "good":
        interval = 1.0 if reps == 0 else 3.0 if reps == 1 and interval < 3 else max(interval * ease, interval + 1)
    else:  # easy
        interval = 4.0 if reps == 0 else max(interval * ease * 1.3, interval + 1)
        ease += 0.15
    return State(round(ease, 3), round(min(interval, MAX_DAYS), 3), reps + 1, lapses)


def due_after(now: datetime, s: State) -> datetime:
    if s.interval_days == 0:
        return now + timedelta(minutes=AGAIN_MINUTES)
    return now + timedelta(days=s.interval_days)
