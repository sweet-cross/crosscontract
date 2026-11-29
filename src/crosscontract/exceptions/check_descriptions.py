"""Plain-English descriptions of the check strings pandera reports."""


def describe_check(check: str) -> str:
    """Return a plain-English description of a pandera check string.

    The description depends only on the check string. A string with no known
    description is returned unchanged.

    Args:
        check (str): The `check` value of a pandera failure case.

    Returns:
        str: The description with the check's actual values filled in, or `check`
        itself when no description is known.
    """
    raise NotImplementedError
