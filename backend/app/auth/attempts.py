"""Slows down password guessing and mass sign-ups. Kept in memory, so it counts for one server process."""
import time
from collections import defaultdict, deque
from fastapi import HTTPException

_seen: dict[str, deque[float]] = defaultdict(deque)


def _recent(key: str, minutes: int) -> deque[float]:
    times, old = _seen[key], time.monotonic() - minutes * 60
    while times and times[0] < old:
        times.popleft()
    return times


def check(key: str, most: int, minutes: int) -> None:
    if len(_recent(key, minutes)) >= most:
        raise HTTPException(429, "Too many tries. Please wait a few minutes and try again.")
    if len(_seen) > 10_000:                  # forget names that have no recent tries
        for k in [k for k in _seen if not _recent(k, minutes)]:
            del _seen[k]


def add(key: str) -> None:
    _seen[key].append(time.monotonic())


def clear(key: str) -> None:
    _seen.pop(key, None)
