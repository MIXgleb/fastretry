"""Ordered list of the rules applied by the checker."""

from typing import (
    TYPE_CHECKING,
)

from scripts._rules.classes import (
    R108,
    R109,
    R110,
    R111,
    R118,
)
from scripts._rules.docstrings import (
    R100,
    R101,
    R102,
    R103,
    R104,
    R105,
    R106,
    R107,
    R114,
)
from scripts._rules.functions import (
    R115,
)
from scripts._rules.modules import (
    R112,
    R113,
    R116,
    R117,
)

if TYPE_CHECKING:
    from typing import (
        Final,
    )

    from scripts._rules.base_rule import (
        BaseRule,
    )

RULES: "Final[tuple[type[BaseRule], ...]]" = (
    R100,
    R101,
    R102,
    R103,
    R104,
    R105,
    R106,
    R107,
    R108,
    R109,
    R110,
    R111,
    R112,
    R113,
    R114,
    R115,
    R116,
    R117,
    R118,
)
"""Every rule, in the order their violations are reported."""
