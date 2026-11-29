"""Failure and latency simulation used by the load balancer labs."""

import asyncio
import random


def should_fail(fail_rate: float, roll: float | None = None) -> bool:
    """True for roughly `fail_rate` of calls. `roll` makes the outcome deterministic in tests."""
    if fail_rate <= 0.0:
        return False
    if fail_rate >= 1.0:
        return True
    value = random.random() if roll is None else roll  # noqa: S311 - not used for security
    return value < fail_rate


async def apply_delay(delay_ms: int) -> None:
    if delay_ms > 0:
        await asyncio.sleep(delay_ms / 1000)
