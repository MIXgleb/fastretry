# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.8.0] - 2026-12-09

### Added

- Runtime introspection: `is_retrying()`, `get_current_stats()`,
  `get_current_run_id()`, `get_stats_for()`, `get_stats_by_run_id()` and
  `get_active_runs()` expose the retry in progress from inside the wrapped
  callable, from its callbacks and from any other thread or task. Run ids are
  unique per process and never reused, and the registry entry is removed when
  the call finishes.
- `RetryStats.snapshot()` returns a detached copy of a run's state with its
  own `AttemptState`, so a caller can read several fields that belong to the
  same moment. Introspection lookups accept a decorated callable, its
  qualified name, an `asyncio.Task` or a `functools.partial`; the registry
  still returns live stats, which are read-only by contract.
- Custom delay: `delay` accepts a callable receiving the attempt index and the
  previous delay and returning the base delay for that attempt, in addition to
  a fixed number and `ExponentialDelay`. The result is jittered like any other
  base delay and must be finite and non-negative; the `WaitCallable` and
  `Delay` types are exported from `fastretry.delays`.
- Option validation when a decorator is created: `attempts`,
  `disable_logging`, `disable_warnings`, `jitter`, `retry_on`, `no_retry_on`,
  `callbacks` and `executor` are type-checked, and unknown callback names are
  rejected, so a mistake is reported before the first retry instead of failing
  inside the retry loop.
- The values configured through `config.retry(...)`, `config.logging(...)` and
  `config.context(...)` are validated at the same moment: the jitter defaults,
  the default callbacks, `async_callback_mode`, `install_default_handler`,
  `unwrap_single_exception` and the logging levels are checked, and the error
  names the option that was configured, not the decorator argument that
  received it.
- `retry()` and `retry_async()` reject unknown keyword arguments with an
  actionable message and a suggestion; options that exist only globally point
  at `config.retry(...)` or `config.logging(...)`.
- Encoding check: `just encodings` normalizes and `just encodings-check`
  verifies that every file tracked by Git is UTF-8 without a byte order mark
  and uses LF line endings, unless `.gitattributes` asks for CRLF (`*.bat`,
  `*.cmd`). The fixing run strips a UTF-8 BOM and converts UTF-16 to UTF-8;
  binary files are skipped, and files that are not valid text are reported
  without being rewritten. Run `just encodings-check` to verify the tree and
  `just encodings` to normalize it.
- Option `retry_if`: one predicate on the outcome of an attempt, called as
  `(result, UNSET)` after a successful call and `(UNSET, exception)` after a
  failed one. Returning `True` retries the outcome, so retries can be driven by
  returned values as well as by exceptions. Exceptions rejected by `retry_on`
  or `no_retry_on` never reach the predicate. A rejected result follows the
  failure path: `on_retry` runs, and a call whose results are all rejected ends
  with `on_failure` and the `fastretry.exceptions.RetryIfError` markers, or with
  `return_default_value` when it is set. Available per decorator and globally
  through `config.retry(retry_if=...)`.
- `fastretry.exceptions.RetryIfError` records every attempt that `retry_if`
  asked to repeat: callbacks see it as `stats.attempt.last_exception`, and it
  reaches the exception group raised after the last attempt. A marker created
  for an exception keeps it as `__cause__`, the link `raise ... from exc`
  creates, while a marker created for a rejected result keeps the value in
  `result`.

### Changed

- **Breaking:** the built-in logger is renamed from `"retry"` to `"fastretry"`;
  its name is exported as `fastretry.logging.FASTRETRY_LOGGER_NAME`.
- The public API is split by feature: `config`, `retry` and `retry_async` are
  imported from the package root, while callbacks live in
  `fastretry.callbacks`, delays in `fastretry.delays`, logging types in
  `fastretry.logging` and runtime introspection in `fastretry.introspection`.

## [0.7.0] - 2026-11-17

### Added

- `Documentation` entry in `[project.urls]`, so the PyPI project page links to
  the Read the Docs site instead of the source repository.
- `config.logging(install_default_handler=...)` option to disable the built-in
  console handler and keep the package silent until the application configures
  `logging`.
- Global option `config.retry(unwrap_single_exception=True)` to re-raise a
  single collected exception as is instead of wrapping it in an exception
  group. Two or more collected exceptions are still raised as a group.
- Global option `config.retry(async_callback_mode=...)` selecting how async
  callbacks of sync functions are dispatched: `"thread_per_call"` (default,
  a thread with its own event loop per callback invocation), and
  `"shared_loop_when_running"` / `"shared_loop_always"` (a process-wide shared
  loop, about 30x less overhead per callback).
- Async callbacks executed in a per-call thread now receive the caller's
  `contextvars`.
- `RetryStats.attempt` now exposes `attempt_started_at`, `attempt_duration`
  (duration of the current attempt, callbacks and delays excluded) and
  `attempt_durations` (durations of every finished attempt).
- `fastretry.__version__` with the installed version. It is resolved lazily
  from the package metadata, so `import fastretry` does not pay for
  `importlib.metadata`.
- Documentation: cookbook, migration guide from tenacity/backoff/retry,
  benchmarks page with `benchmarks/benchmark.py`, contributing guide and the
  changelog page in Sphinx.

### Changed

- **Breaking:** `RetryStats.attempt.elapsed` is renamed to `total_elapsed`; the
  built-in log format and `log_extra` use `total_elapsed` as well.
- **Breaking:** the `sync_sleep_call` and `async_sleep_call` global options are
  removed from `config.retry(...)`.
- **Breaking:** the `sleep_call` argument is removed from the `SyncRetrying` and
  `AsyncRetrying` classes. Delays are now always slept with `time.sleep` in
  synchronous retries and `asyncio.sleep` in asynchronous ones, so a custom
  sleep function can no longer be passed.
- **Breaking:** `attempts` and `delay` of the `SyncRetrying` and `AsyncRetrying`
  classes are now read-only properties instead of attributes. They expose the
  effective values after validation (an `attempts` below 1 becomes 1, a
  negative fixed `delay` becomes 0) and can no longer be assigned after
  construction.
- Logging no longer touches global `logging` state at import time. The built-in
  console handler is created lazily on the first log message, writes to
  `sys.stderr`, and is installed only when the application has not configured
  `logging`.
- `return_default_value` is now typed statically: the decorated callable's
  return type is widened with the type of the default value (`R | D`). The
  runtime `UserWarning` for a type mismatch was removed together with the
  internal `TypeChecker` helper.

### Fixed

- `retry_async` no longer wraps an already asynchronous function into a second
  coroutine.
- Decorating an async function with options no longer collapses the signature to
  `Never`.

### Tests

- Documentation is built in CI with `-W --keep-going` in a separate `docs` job,
  so a broken cross-reference or a docstring that Sphinx cannot parse fails the
  pull request instead of the release.

## [0.6.1] - 2026-10-20

### Added

- `pre-commit` configuration and hooks for `ruff`, `mypy`, `pyrefly`, and other checks.
- `update-pre-commit.yml` workflow for automatic hook updates.
- `justfile` with common development tasks (`format`, `lint`, `test`, `docs`, `build`, etc.).
- Renovate configuration (`renovate.json`) for automated dependency updates, replacing Dependabot.
- Read the Docs (RTD) configuration (`.readthedocs.yaml`) and project setup.

### Changed

- **Breaking (docs):** moved documentation from GitHub Pages to Read the Docs. GitHub Pages and `docs.yml` workflow removed.
- Removed Dependabot configuration and its auto-merge workflow.
- Improved warning messages for type mismatch in `return_default_value` and swallowed exceptions in callbacks.

### Fixed

- Documentation API reference now lists `retry` and `retry_async` first, before other symbols.

## [0.6.0] - 2026-10-19

### Added

- Sphinx documentation under `docs/source/`:
  - `conf.py` — Sphinx configuration (Furo theme, napoleon, MyST, autodoc).
  - `index.md` — landing page, includes `README.md` via MyST.
  - `api.md` — API reference generated from docstrings.
- Documentation builds cleanly with `-W` (warnings as errors).
- `docs` dependency group to `pyproject.toml`.
- `docs.yml` — builds Sphinx docs on push/PR to `main`, deploys to GitHub Pages on push to `main` via `actions/deploy-pages`.
- `coverage-badge.yml` — separate workflow that runs tests on Python 3.13, generates `coverage.json`, and updates the coverage badge in `README.md` via `H3nSte1n/coverage-badge-creator`. Runs only on `push` to `main` to avoid concurrent commits from the test matrix.

### Changed

- `ci.yml` — removed `contents: write`, `persist-credentials`, and the `Update coverage badge` step. Tests no longer write to the repository.
- `dependabot.yml` — daily updates for GitHub Actions and `uv` dependencies at 02:00 UTC.
- `.gitignore` — added `coverage.json`

## [0.5.3] - 2026-10-18

### Added

- Coverage badge generation via `H3nSte1n/coverage-badge-creator`
  in CI, with the badge committed to `README.md` automatically.
- Dependabot configuration for automated updates of GitHub Actions and
  `uv` dependencies, with auto-merge for patch and minor updates.

### Changed

- `README.md` rewritten with installation, usage examples, options
  reference, and configuration guide.
- All keys in `TypedDict` definitions are now `ReadOnly`, preventing
  accidental mutation.

### Tests

- Added tests verifying that all `TypedDict` keys are `ReadOnly`.

## [0.5.1] - 2026-10-16

### Fixed

- CI/CD pipeline fixes for Trusted Publishing.

## [0.5.0] - 2026-10-16

### Added

- `uv` as the project's package manager, with a committed `uv.lock` for
  reproducible installs.
- `README.md` with installation and usage examples.
- GitHub Actions `CI` workflow: lint, format check, type check, and tests
  across supported Python versions.
- GitHub Actions `Publish` workflow: build, publish to TestPyPI, then
  publish to PyPI via Trusted Publishing.
- `[tool.uv]` configuration in `pyproject.toml`.

### Changed

- **Breaking:** minimum supported Python version raised to 3.13.

## [0.4.0] - 2026-10-16

### Added

- `_compat` package: version-gated imports for typing constructs and
  shared type aliases.
- `LICENSE` file (MIT).
- `CHANGELOG.md`.

### Changed

- **Breaking:** renamed the project from `retry` to `fastretry`. The
  import path is now `fastretry` instead of `retry`.
- **Breaking:** renamed modules under `fastretry._utils` to drop the
  leading underscore: `_callbacks` → `callbacks`, `_delay` → `delay`,
  `_logs` → `logs`, `_stats` → `stats`, `_warnings` → `warnings`.
- **Breaking:** renamed `_unset.py` to `sentinels.py` and
  `_function_types.py` to `functions.py`.
- Internal `__init__` modules no longer re-export imports.
- Docstrings reformatted to be shorter and focused on purpose.

### Fixed

- Correct `stacklevel` in emitted warnings.

### Tests

- 100% test coverage, including branch coverage.

## [0.3.0] - 2026-10-15

### Added

- `retry_async` decorator: runs sync and coroutine functions
  asynchronously, always returning a coroutine function. Sync callables
  are executed in an executor so the event loop is not blocked.
- `executor` option for `retry_async`: pass a `concurrent.futures.Executor`
  instance to use a custom executor.
- Context variables are propagated to executor threads via
  `contextvars.copy_context`.
- `is_coroutine_function` helper with `TypeIs` narrowing.

### Changed

- `retry` dispatches sync functions to `SyncRetrying` and coroutine
  functions to `AsyncRetrying`. Use `retry_async` to run a sync function
  in an executor.
- `FunctionTypes` replaced with `TypeChecker`.
- `RetryKwargs` split into `RetryKwargs` and `RetryWithExecutorKwargs`.
- `TypedDict` definitions now use `closed=True` (via `typing_extensions`)
  to reject unknown keys at type-check time.
- Return type of `retry` and `retry_async` decorators changed from
  `Awaitable` to `CoroutineType` for more precise typing.

### Fixed

- All type checker errors reported by mypy and pyrefly.

### Tests

- 100% test coverage, including branch coverage.

## [0.2.0] - 2026-10-08

### Added

- `config.context` context manager for per-task / per-thread defaults.
- Global defaults via `config.retry(...)` and `config.logging(...)`.
- `ExponentialDelay` with backoff factor and max delay.
- Jitter strategies: `"none"`, `"full"`, `"equal"`, `"decorrelated"`.
- Lifecycle callbacks: `on_success`, `on_retry`, `on_failure`.
- Logging via a shared `"retry"` logger with per-kind levels.
- `RetryStats` passed to callbacks.

### Changed

- Failure raises an `ExceptionGroup` (or `BaseExceptionGroup`) instead of
  the last exception, so callers can inspect every attempt.

### Tests

- Full test suite with 100% coverage.

## [0.1.0] - 2026-10-01

### Added

- Initial release: `retry` decorator for sync and async functions.
- `SyncRetrying` and `AsyncRetrying` strategies.
- Configurable attempts, delay, retry conditions, and logging.
