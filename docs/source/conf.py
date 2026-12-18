"""Configuration file for the Sphinx documentation builder."""

import logging
import pathlib
import sys
import tomllib
from typing import (
    TYPE_CHECKING,
    cast,
    override,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )

    import sphinx.application


# -- Path setup --------------------------------------------------------------
_ROOT: "Final[pathlib.Path]" = pathlib.Path(__file__).resolve().parent.parent.parent
"""Repository root: ``fastretry`` is imported from it and ``pyproject.toml`` is read from it."""

sys.path.insert(0, str(_ROOT))


def _get_project_meta() -> dict[str, object]:
    """
    Read the project metadata from ``pyproject.toml``.

    Returns
    -------
    dict[str, object]
        Contents of the ``[project]`` table.

    """
    with (_ROOT / "pyproject.toml").open(mode="rb") as pyproject:
        return cast("dict[str, object]", tomllib.load(pyproject)["project"])


# -- Project information -----------------------------------------------------
project_meta = _get_project_meta()
"""[project] table of ``pyproject.toml``: the source of the name and version."""
project = str(project_meta["name"])
"""Project name shown in the sidebar and the page titles."""
copyright = "2026, Gleb Mikhalev"
"""Copyright notice shown in the HTML footer."""
author = "Gleb Mikhalev"
"""Author of the project, also used in the HTML meta tags."""
release = str(project_meta["version"])
"""Released version, read from ``pyproject.toml`` so the docs never drift."""

# -- General configuration ---------------------------------------------------
extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.intersphinx",
    "sphinx.ext.viewcode",
    "sphinx_autodoc_typehints",
    "sphinx_copybutton",
    "myst_parser",
]
"""Sphinx extensions: autodoc, Napoleon, intersphinx, viewcode, MyST and helpers."""

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
}
"""Intersphinx targets, so references to the standard library resolve to its docs."""

templates_path = ["_templates"]
"""Directory with template overrides."""
source_suffix = {".rst": "restructuredtext", ".md": "markdown"}
"""Supported source formats: reStructuredText and Markdown (MyST)."""
master_doc = "index"
"""Root document of the build."""
language = "en"
"""Documentation language."""
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]
"""Files and directories that never end up in the build output."""
add_module_names = False
"""Hide module prefixes in API titles: ``retry`` instead of ``fastretry.retry``."""

# -- autodoc -----------------------------------------------------------------
autodoc_default_options: dict[str, object] = {
    "members": True,
    "undoc-members": True,
    "show-inheritance": True,
    "member-order": "bysource",
    "exclude-members": "__dict__,__weakref__",
}
"""What autodoc includes: every member, in source order, with inheritance."""
autodoc_typehints = "description"
"""Render type hints in the description instead of the signature."""
autodoc_typehints_description_target = "documented"
"""Only render hints that the docstring describes, so nothing is duplicated."""

# -- napoleon ----------------------------------------------------------------
napoleon_numpy_docstring = True
"""Parse NumPy-style docstrings in addition to Google-style ones."""
napoleon_use_param = True
"""Render ``:param:`` fields as separate definition-list entries."""
napoleon_use_rtype = True
"""Render ``:rtype:`` as its own field, not inline with the description."""

# -- MyST --------------------------------------------------------------------
myst_enable_extensions = [
    "colon_fence",
    "deflist",
]
"""MyST extensions enabled in Markdown sources."""

# -- Options for HTML output -------------------------------------------------
html_theme = "furo"
"""HTML theme."""
html_static_path = ["_static"]
"""Static assets directory, such as custom CSS."""
html_title = "fastretry"
"""Title shown in the sidebar and the browser tab."""

# -- Link checking -----------------------------------------------------------
nitpicky = True
"""Fail on unresolvable cross-references, so a broken link cannot reach the site."""
nitpick_ignore = [
    ("py:meth", "asyncio.AbstractEventLoop.run_in_executor"),
    ("py:type", "fastretry._utils.callbacks.CallbackType"),
    ("py:class", "fastretry._decorators.retry._RetryDecorator"),
    ("py:class", "fastretry._decorators.retry._RetryDecoratorWithDefault"),
    ("py:class", "fastretry._decorators.retry_async._RetryAsyncDecorator"),
    ("py:class", "fastretry._decorators.retry_async._RetryAsyncDecoratorWithDefault"),
    ("py:class", "fastretry._groups.base_group.RetryGroup"),
    ("py:class", "fastretry._groups.tasks.TaskCall"),
    ("py:class", "fastretry._utils.logs.Log"),
    ("py:class", "fastretry._utils.delays.WaitCallable"),
    ("py:class", "fastretry._utils.stats.DecoratorOptions"),
    ("py:class", "fastretry._utils.stats.GlobalOptions"),
    ("py:class", "fastretry._utils.stats.CallOptions"),
    ("py:class", "fastretry._utils.stats.AttemptState"),
    ("py:class", "fastretry._compat.sentinels.UnsetType"),
    ("py:class", "fastretry._compat.types.RetryGroupKwargs"),
    ("py:class", "Log"),
    ("py:class", "DecoratorOptions"),
    ("py:class", "GlobalOptions"),
    ("py:class", "CallOptions"),
    ("py:class", "AttemptState"),
    ("py:class", "RetryGroup"),
]
"""Unresolvable targets: private classes and names without a module path."""


def setup(_: "sphinx.application.Sphinx") -> None:
    """Register the documentation build hooks."""
    exclude_warnings = (
        "duplicate object description of fastretry.callbacks.RetryCallbacks.on_success",
        "duplicate object description of fastretry.callbacks.RetryCallbacks.on_retry",
        "duplicate object description of fastretry.callbacks.RetryCallbacks.on_failure",
        "duplicate object description of fastretry.callbacks.RetryStats.log",
        "duplicate object description of fastretry.callbacks.RetryStats.decorator",
        "duplicate object description of fastretry.callbacks.RetryStats.global_options",
        "duplicate object description of fastretry.callbacks.RetryStats.call",
        "duplicate object description of fastretry.callbacks.RetryStats.attempt",
        "duplicate object description of fastretry.introspection.RetryStats.log",
        "duplicate object description of fastretry.introspection.RetryStats.decorator",
        "duplicate object description of fastretry.introspection.RetryStats.global_options",
        "duplicate object description of fastretry.introspection.RetryStats.call",
        "duplicate object description of fastretry.introspection.RetryStats.attempt",
        "duplicate object description of fastretry._utils.stats.RetryStats",
        "duplicate object description of fastretry.groups.RetryGroupResult.ok",
        "duplicate object description of fastretry.groups.RetryGroupResult.results",
        "duplicate object description of fastretry.groups.RetryGroupResult.errors",
        "duplicate object description of fastretry.groups.RetryGroupResult.failed",
        "duplicate object description of fastretry.groups.RetryGroupResult.error",
    )

    class _DupFilter(logging.Filter):
        @override
        def filter(
            self,
            record: logging.LogRecord,
        ) -> bool:
            message = record.getMessage()
            return not any(warn in message for warn in exclude_warnings)

    logging.getLogger("sphinx").addFilter(_DupFilter())
