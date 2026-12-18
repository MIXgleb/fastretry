"""
Micro-benchmarks of the per-call cost of fastretry.

Run it with the libraries you want to compare::

    uv run --with tenacity --with backoff python benchmarks/benchmark.py
"""

import asyncio
import gc
import sys
import time
from typing import (
    TYPE_CHECKING,
)

from fastretry import (
    retry,
    retry_async,
)

if TYPE_CHECKING:
    from collections.abc import (
        Awaitable,
        Callable,
    )
    from typing import (
        Final,
    )


_ITERATIONS: "Final[int]" = 20_000
"""Calls per sample."""

_REPEAT: "Final[int]" = 5
"""Samples per case; the best sample is reported."""

_EXECUTOR_ITERATIONS: "Final[int]" = 1_000
"""Awaits per sample for the executor case, which is orders of magnitude slower."""

_ATTEMPTS: "Final[int]" = 3
"""Attempts configured for every library, so the wrappers are comparable."""

_fastretry_calls: list[int] = [0]
"""Call counter for ``fastretry_one_retry``: odd calls raise, so every other one is retried."""


def measure(
    func: "Callable[..., object]",
    *,
    iterations: int = _ITERATIONS,
) -> float:
    """
    Measure the per-call time of a callable.

    Parameters
    ----------
    func : Callable
        Callable to measure; it must not need arguments.
    iterations : int, ``optional``
        Calls per sample, by default 20 000.

    Returns
    -------
    float
        Best per-call time in microseconds. The best sample is used instead
        of the mean, because the minimum is the least affected by scheduler
        noise and garbage collection pauses.

    """
    samples: list[float] = []

    for _ in range(_REPEAT):
        gc.collect()
        started_at = time.perf_counter()

        for _ in range(iterations):
            func()

        samples.append((time.perf_counter() - started_at) / iterations * 1e6)

    return min(samples)


async def measure_async(
    func: "Callable[..., Awaitable[object]]",
    *,
    iterations: int = _ITERATIONS,
) -> float:
    """
    Measure the per-await time of a coroutine function.

    Parameters
    ----------
    func : Callable
        Coroutine function to measure; it must not need arguments.
    iterations : int, ``optional``
        Awaits per sample, by default 20 000.

    Returns
    -------
    float
        Best per-await time in microseconds, see :func:`measure`.

    """
    samples: list[float] = []

    for _ in range(_REPEAT):
        gc.collect()
        started_at = time.perf_counter()

        for _ in range(iterations):
            await func()

        samples.append((time.perf_counter() - started_at) / iterations * 1e6)

    return min(samples)


def plain() -> int:
    """
    Return a constant, as the undecorated baseline.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


@retry(attempts=_ATTEMPTS, disable_logging=True)
def fastretry_success() -> int:
    """
    Succeed on the first attempt through a retry decorator.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


@retry(attempts=2, disable_logging=True)
def fastretry_one_retry() -> int:
    """
    Fail on odd calls, so half of them need a retry.

    Returns
    -------
    int
        Constant ``1``.

    Raises
    ------
    ValueError
        On every odd call, to force a retry.

    """
    _fastretry_calls[0] += 1

    if _fastretry_calls[0] % 2:
        msg = "retry me"
        raise ValueError(msg)

    return 1


async def async_plain() -> int:
    """
    Return a constant from a coroutine, as the undecorated baseline.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


@retry(attempts=_ATTEMPTS, disable_logging=True)
async def fastretry_coroutine() -> int:
    """
    Await a coroutine through ``retry``, the recommended way.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


@retry_async(attempts=_ATTEMPTS, disable_logging=True)
async def fastretry_async_coroutine() -> int:
    """
    Await a coroutine through ``retry_async``.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


@retry_async(attempts=_ATTEMPTS, disable_logging=True)
def fastretry_sync_in_executor() -> int:
    """
    Run a plain callable in an executor through ``retry_async``.

    Returns
    -------
    int
        Constant ``1``.

    """
    return 1


def _tenacity_cases() -> "dict[str, Callable[..., object]]":
    """
    Build the tenacity cases, if tenacity is installed.

    Returns
    -------
    dict[str, Callable]
        Cases keyed by display name; empty when tenacity is missing.

    """
    try:
        # pyrefly: ignore[missing-import]
        import tenacity  # ruff: ignore[import-outside-top-level]
    except ImportError:
        return {}

    @tenacity.retry(  # type: ignore[untyped-decorator]
        stop=tenacity.stop_after_attempt(_ATTEMPTS),
        wait=tenacity.wait_none(),
        reraise=True,
    )
    def tenacity_success() -> int:
        return 1

    return {"tenacity, success": tenacity_success}


def _backoff_cases() -> "dict[str, Callable[..., object]]":
    """
    Build the backoff cases, if backoff is installed.

    Returns
    -------
    dict[str, Callable]
        Cases keyed by display name; empty when backoff is missing.

    """
    try:
        # pyrefly: ignore[missing-import]
        import backoff  # ruff: ignore[import-outside-top-level]
    except ImportError:
        return {}

    @backoff.on_exception(  # type: ignore[untyped-decorator]
        backoff.constant,
        ValueError,
        max_tries=_ATTEMPTS,
        jitter=None,
    )
    def backoff_success() -> int:
        return 1

    return {"backoff, success": backoff_success}


def main() -> None:
    """Run every case and print Markdown tables."""
    cases: dict[str, Callable[..., object]] = {
        "plain call": plain,
        "fastretry, success": fastretry_success,
        "fastretry, one retry": fastretry_one_retry,
        **_tenacity_cases(),
        **_backoff_cases(),
    }

    baseline = measure(cases.pop("plain call"))

    print(f"Python {sys.version.split()[0]} on {sys.platform}")
    print()
    print("| Case | us per call | vs plain |")
    print("|---|---:|---:|")
    print(f"| plain call | {baseline:.2f} | 1.0x |")

    for name, case in cases.items():
        microseconds = measure(case)
        ratio = microseconds / baseline
        print(f"| {name} | {microseconds:.2f} | {ratio:.1f}x |")

    async_baseline = asyncio.run(measure_async(async_plain))

    async_cases: dict[str, tuple[Callable[..., Awaitable[object]], int]] = {
        "retry over a coroutine": (fastretry_coroutine, _ITERATIONS),
        "retry_async over a coroutine": (fastretry_async_coroutine, _ITERATIONS),
        "retry_async over a sync function": (fastretry_sync_in_executor, _EXECUTOR_ITERATIONS),
    }

    print()
    print("| Async case | us per await | vs plain |")
    print("|---|---:|---:|")
    print(f"| plain await | {async_baseline:.2f} | 1.0x |")

    for name, (case, iterations) in async_cases.items():
        microseconds = asyncio.run(measure_async(case, iterations=iterations))
        ratio = microseconds / async_baseline
        print(f"| {name} | {microseconds:.2f} | {ratio:.1f}x |")


if __name__ == "__main__":
    main()
