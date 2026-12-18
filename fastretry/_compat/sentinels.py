"""Sentinel type and value standing for an omitted argument."""

from typing import (
    TYPE_CHECKING,
    final,
    override,
)

if TYPE_CHECKING:
    from typing import (
        Final,
        Literal,
    )


@final
class UnsetType:
    """
    Sentinel type meaning "no value provided".

    Used instead of ``None`` to distinguish "user did not pass anything"
    from "user explicitly passed ``None``" (which may be a valid value).
    """

    __slots__ = ()

    @override
    def __repr__(self) -> "Literal['<unset>']":
        """
        Render the sentinel for humans.

        Returns
        -------
        Literal['<unset>']
            Constant ``"<unset>"``.

        """
        return "<unset>"


UNSET: "Final[UnsetType]" = UnsetType()
"""Singleton instance of :class:`UnsetType`."""
