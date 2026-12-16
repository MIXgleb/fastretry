# fastretry

[![test](https://github.com/MIXgleb/fastretry/actions/workflows/ci.yml/badge.svg)](https://github.com/MIXgleb/fastretry/actions/workflows/ci.yml)
![](https://img.shields.io/badge/Coverage-100%25-83A603.svg?prefix=$coverage$)
[![Python](https://img.shields.io/pypi/pyversions/fastretry)](https://pypi.org/project/fastretry/)
[![PyPI](https://img.shields.io/pypi/v/fastretry)](https://pypi.org/project/fastretry/)


Retry decorator for synchronous and asynchronous functions.

- Sync and async functions, selected automatically.
- Fixed or exponential backoff, with optional jitter.
- Lifecycle callbacks for success, retry, and failure.
- Configurable per decorator or globally.
- Run sync functions in an executor from async code.
- Runtime introspection of the retry in progress (`fastretry.introspection`):
  `is_retrying()`, `get_current_stats()` and lookups of other runs
  (`get_stats_for()`, `get_active_runs()`).
- 100% test coverage.

**Documentation:** <https://fastretry.readthedocs.io/>

## Installation

```bash
pip install fastretry
```

Requires Python 3.13 or newer.

## Usage

### Sync function

```python
from fastretry import retry


@retry(attempts=3, delay=1.0)
def fetch() -> bytes: ...
```

### Async function

Use the regular `retry` for coroutine functions: it awaits them directly
and returns a coroutine function.

```python
from fastretry import retry


@retry(attempts=3, delay=1.0)
async def fetch() -> bytes: ...
```

### Sync function, called asynchronously

Use `retry_async` to run a sync function in an executor so the event
loop is not blocked. The decorator always returns a coroutine function,
so callers must `await` it.

```python
from fastretry import retry_async


@retry_async(attempts=3, delay=1.0)
def blocking_io() -> bytes: ...


async def main() -> None:
    data = await blocking_io()
```

`retry_async` is meant for sync callables like this one. When a code base
wants one decorator that always returns a coroutine — for sync and async
callables alike — import it under the usual name:

```python
from fastretry import retry_async as retry
```

## Options

All options are optional and fall back to global defaults.

| Option | Description |
|---|---|
| `attempts` | Number of attempts. Default: `1`. |
| `delay` | Delay between attempts. `float` for a fixed delay, `ExponentialDelay` for exponential backoff. Default: `0`. |
| `jitter` | Jitter strategy: `"none"`, `"full"`, `"equal"`, `"decorrelated"`. |
| `return_default_value` | Value returned on failure instead of raising. |
| `retry_on` | Exception types that trigger a retry. Default: `Exception`. |
| `no_retry_on` | Exception types that are never retried. Takes precedence. |
| `retry_if` | Predicate on the outcome — `(result, exception)` — that decides whether an attempt is retried. |
| `callbacks` | Lifecycle callbacks: `on_success`, `on_retry`, `on_failure`. |
| `disable_logging` | Disable all logging. |
| `disable_warnings` | Disable all warnings. |
| `executor` | (`retry_async` only) Executor used to run sync functions. |

### Exponential backoff

```python
from fastretry import retry
from fastretry.delays import ExponentialDelay


@retry(attempts=5, delay=ExponentialDelay(delay=1.0, backoff_factor=2.0, max_delay=30.0))
def fetch() -> bytes: ...
```

### Jitter

```python
@retry(attempts=5, delay=ExponentialDelay(delay=1.0), jitter="full")
def fetch() -> bytes: ...
```

Strategies: `"none"`, `"full"`, `"equal"`, `"decorrelated"`.

### Custom delay

Pass a callable to compute the delay for every retry. It receives the 1-based
attempt index and the delay used after the previous attempt (`None` on the
first retry), and returns the base delay in seconds:

```python
from fastretry import retry


def linear(retry_index: int, previous_delay: float | None) -> float:
    return 0.5 * retry_index


@retry(attempts=5, delay=linear)
def fetch() -> bytes: ...
```

Jitter is applied on top of the returned value. The callable must return a
finite non-negative number; `WaitCallable` and `Delay` are exported from
`fastretry.delays` for annotations.

### Return a default value instead of raising

```python
@retry(attempts=3, return_default_value=None)
def fetch() -> bytes: ...
```

When all attempts fail, the wrapper returns `return_default_value`
instead of raising. The return type is widened statically with the type of
the default value, so type checkers see `fetch` above as
`Callable[[], bytes | None]` — no changes are needed on your side.

### Retry on specific exceptions

```python
@retry(attempts=3, retry_on=(TimeoutError, ConnectionError))
def fetch() -> bytes: ...
```

### Never retry specific exceptions

```python
@retry(attempts=3, no_retry_on=ValueError)
def fetch() -> bytes: ...
```

### Retry on a result or an exception

`retry_if` receives the outcome of every attempt: `(result, UNSET)` after a
successful call and `(UNSET, exception)` after a failed one. Return `True` to
make another attempt, so one predicate covers both branches:

```python
from fastretry import retry


@retry(attempts=5, delay=1.0, retry_if=lambda result, _exception: result is None)
def poll_status() -> str | None: ...


@retry(attempts=3, retry_if=lambda _result, exception: isinstance(exception, TimeoutError))
def fetch() -> bytes: ...
```

`UNSET` is the sentinel used for the argument that does not apply to the
outcome, so test the branch you care about — `result is None` or
`isinstance(exception, BaseException)` — instead of comparing with `None`.
Exceptions that `retry_on` or `no_retry_on` reject never reach the predicate.
A rejected result follows the same path as a failed attempt: the wrapper calls
`on_retry`, and when the last attempt rejects its result too, `on_failure` runs
and the wrapper raises the `RetryIfError` marker — or the group of them — unless
`return_default_value` is set.

Every attempt the predicate retries is recorded as a
`fastretry.exceptions.RetryIfError`, which callbacks and logs see as
`stats.attempt.last_exception`. A marker describing an exception keeps that
exception as `__cause__` — the link `raise ... from exc` creates — so the
original traceback survives and the final exception group holds one marker per
attempt. A marker describing a rejected result keeps the value in `.result`
instead, so `on_retry` can inspect what was rejected.

### Callbacks

```python
from fastretry import retry
from fastretry.callbacks import RetryStats


def on_retry(stats: RetryStats) -> None:
    print(f"attempt {stats.attempt.retry_index} failed: {stats.attempt.last_exception!r}")


@retry(attempts=3, callbacks={"on_retry": on_retry})
def fetch() -> bytes: ...
```

Available keys: `on_success`, `on_retry`, `on_failure`. Callbacks may be
sync or async. Pass `None` for a key to disable that callback, or pass
`callbacks=None` to disable all of them.

#### Async callbacks on sync functions

Async callbacks are awaited in the same loop when the wrapped function is a
coroutine, so they are cheap. On a **sync** function the callback has to be
run in a loop of its own:

- when no event loop is running in the calling thread, `asyncio.run()` is
  used — cheap;
- when an event loop **is** already running, a new thread with a fresh event
  loop is used for every callback, and the caller blocks until it completes.
  This is the safest and most isolated behavior, but it costs roughly **3 ms
  per callback** (the callback still sees the caller's `contextvars`).

If callbacks are a hot path for sync functions, the dispatch can be switched
to a process-wide shared loop:

```python
from fastretry import config

config.retry(async_callback_mode="shared_loop_when_running")
```

| `async_callback_mode` | Behavior |
|---|---|
| `"thread_per_call"` (default) | `asyncio.run()` without a running loop; a new thread with its own loop per callback otherwise |
| `"shared_loop_when_running"` | a process-wide loop instead of the per-call thread (≈0.1 ms per callback); `asyncio.run()` when no loop is running |
| `"shared_loop_always"` | the process-wide loop in every case |

The shared modes trade isolation for speed: callbacks are serialized in one
daemon thread, one slow callback delays the others, and the loop is created
lazily and recreated in a `fork()`ed child. Configure them only if you
understand these trade-offs; sync callbacks are the simplest way to avoid
the cost entirely.

## Groups of functions

`retry_group` runs several callables with one set of retry options and tells
you which outcome belongs to which callable. Every task is wrapped by its own
retry loop, so attempts, delays, `retry_if`, callbacks and logging work per
task:

```python
from fastretry import retry_group


def fetch_profile() -> dict[str, str]: ...


def fetch_flags() -> dict[str, bool]: ...


group = retry_group(fetch_profile, fetch_flags, attempts=3, delay=0.5)

result = group.run()

if result:
    profile = result.results["fetch_profile"]
    flags = result.results["fetch_flags"]
else:
    print(f"{result.failed} failed: {result.error!r}")
```

A task is either a callable that is invoked without arguments, a tuple with the
callable and the positional arguments it is invoked with, or `task(...)`, which
also takes keyword arguments. The forms can be mixed, and one callable can be
run several times, each copy with its own retry loop:

```python
from fastretry.groups import task

group = retry_group((fetch, "profile"), task(fetch, key="flags"), attempts=3)

result = group.run()

assert list(result.results) == ["fetch", "fetch#2"]
```

`run()` is the only entry point, and whether it must be awaited depends on the
tasks: a group of plain callables is read at once, while a group with at least
one coroutine function is awaited with `await group.run()`. The plain callables
of such a group run in the event loop's executor, so they never block the loop
and overlap with the coroutine tasks:

```python
async def fetch_avatar() -> bytes: ...


def warm_cache() -> None: ...


group = retry_group(fetch_profile_async, fetch_avatar, warm_cache, attempts=3)

result = await group.run()
```

The coroutine tasks start together by default. Pass `concurrency="sequential"`
to `run()` to await the tasks one after another instead, for example to respect
a rate limit:

```python
result = await group.run(concurrency="sequential")
```

By default the first failure stops the group: tasks that have not started yet
are skipped, running coroutine tasks are cancelled, and `result.failed` names
the task that broke the run. Pass `on_error="collect"` to run everything
and collect every outcome instead, the way `asyncio.gather` reports them:

```python
result = group.run(on_error="collect")

for name, outcome in result.results.items():
    if isinstance(outcome, BaseException):
        print(f"{name} failed: {outcome!r}")
```

`RetryGroupResult` exposes `ok`, `results`, `errors`, `failed` and `error`;
the object is truthy only when every task succeeded, and
`result.raise_for_error()` re-raises the first failure. Tasks are keyed by
their qualified names, so a callable passed twice is reported as `name`,
`name#2` and so on; a `functools.partial` takes the name of the callable it
wraps. Control-flow exceptions (`KeyboardInterrupt`, `SystemExit`,
`asyncio.CancelledError`) are never collected: they abort the group and reach
the caller.

One group class covers both cases, so `group.run()` and `await group.run()` both
type-check: the `await` is needed only when a task is a coroutine function. The
tasks of such a group start when their run is awaited, so a result that is never
awaited stays empty and Python reports its coroutine as never awaited. The result
and the task helper live in `fastretry.groups`:

```python
from fastretry.groups import RetryGroupResult, task
```

## Configuration

Global defaults apply to all subsequently created decorators.

```python
from fastretry import config
from fastretry.logging import LogLevel

config.retry(attempts=3, delay=1.0)
config.logging(level_success=LogLevel.INFO)
```

Per-decorator options passed to `@retry(...)` take precedence over
global defaults.

### Validation

Options are checked as early as possible, so a typo is reported at the line
that contains it instead of surfacing inside a retry loop.

Keyword arguments are validated when the decorator is created:

```python
from fastretry import retry

retry(attempt=4)
# TypeError: retry() got an unexpected keyword argument 'attempt';
# did you mean `attempts`?

retry(unwrap_single_exception=True)
# TypeError: `unwrap_single_exception` is a global option,
# configure it via `config.retry(...)`
```

Values are validated when the decorator is applied to a function, before the
first call:

```python
from fastretry import retry


@retry(attempts="3")
def fetch() -> bytes: ...


# TypeError: attempts must be an int, got str
```

The same rules apply to the defaults: `config.retry(attempts="3")` is accepted,
and the error is raised when the next decorator is created. Values that never
reach a decorator argument are checked at the same moment, and the error names
the option that was configured:

```python
from fastretry import config, retry

config.retry(jitter_for_fixed="sometimes")


@retry()
def fetch() -> bytes: ...


# ValueError: jitter_for_fixed must be one of 'decorrelated', 'equal',
# 'full', 'none', got 'sometimes'
```

### Per-context overrides

`config.context` installs a fresh copy of the defaults for the duration
of the block. Changes are isolated to the current context: each asyncio
task or thread sees its own instance.

```python
from fastretry import config

with config.context(attempts=5, delay=2.0):
    ...
```

### Reset

```python
config.reset()
```

Restores all defaults to their factory values. Useful in tests.

## Logging

Logging is handled by the standard `logging` module through a logger
named `"fastretry"`.

A console handler writing to `sys.stderr` is installed automatically on
the first log message, so retry warnings and failures are visible
without any setup:

```python
from fastretry import retry


@retry(attempts=3)
def fetch() -> bytes: ...
```

To take full control, configure `logging` in your application
(`logging.basicConfig()`, `logging.dictConfig()`, or a handler on the
`"fastretry"` logger). Once the `"fastretry"` logger or any of its ancestors has
handlers, the built-in handler is **not** installed and your
configuration is used as is. The decision is taken on the first log
message, so configure `logging` during application startup.

To keep the package completely silent until you configure `logging`.

```python
from fastretry import config

config.logging(install_default_handler=False)
```

Each log kind has its own level:

```python
from fastretry import config
from fastretry.logging import LogLevel

config.logging(
    level_success=LogLevel.OFF,
    level_retry=LogLevel.WARNING,
    level_failure=LogLevel.ERROR,
    level_sleep=LogLevel.OFF,
    traceback_min_level=LogLevel.ERROR,
)
```

Set a level to `LogLevel.OFF` to disable that kind.

## Failure handling

When all attempts fail:

- If `return_default_value` is provided, the wrapper returns it.
- Otherwise, the wrapper raises an `ExceptionGroup` containing every
  exception from every attempt, in order.

```python
try:
    fetch()
except* ValueError as eg:
    for exc in eg.exceptions:
        ...
```

### Re-raise the single exception as is

Migration helper for code coming from `tenacity` or `backoff`, where
callers expect the original exception. Enable it globally:

```python
from fastretry import config

config.retry(unwrap_single_exception=True)
```

Now a failure with exactly one collected exception is re-raised
directly, so regular `except` blocks work:

```python
@retry(attempts=1)
def fetch() -> bytes: ...


try:
    fetch()
except ValueError:
    ...
```

Two or more collected exceptions still produce an exception group.

Exceptions that do **not** match `retry_on` (or match `no_retry_on`)
are not retried and propagate immediately. With the default
configuration, this includes `KeyboardInterrupt`, `SystemExit`, and
`asyncio.CancelledError`.

## Development

This project uses `uv` for dependency management and `just` as a task runner.

### Prerequisites

Install `uv` and `just`:

```bash
# uv (Python package manager)
pip install uv

# just (task runner)
uv tool install rust-just
```

### Common Commands

All development tasks are available via `just`. Run `just` without arguments to see the full list.

```bash
just ci               # run all checks (used by CI)
just check            # run all linters and type checks
just format           # format code with ruff
just format-check     # format code without modifying with ruff
just encodings        # normalize file encodings (UTF-8 without BOM, LF)
just encodings-check  # check file encodings without modifying
just ruff             # lint with ruff
just mypy             # type check with mypy
just pyrefly          # type check with pyrefly
just test             # run tests with coverage
just test-fast        # run tests without coverage (fast)
just benchmark        # run the micro-benchmarks
just docs             # build documentation locally
just docs-no-warn     # build documentation locally without failing on warnings
just build            # build wheel and sdist
just sync             # sync dependencies
just update           # update dependencies
just clean            # clean build artifacts and caches
```

### Pre-commit hooks

The project uses `pre-commit` to run checks before each commit:

```bash
uv run pre-commit install
```

After installation, `ruff`, `mypy`, `pyrefly`, and other hooks will run automatically on `git commit`.
