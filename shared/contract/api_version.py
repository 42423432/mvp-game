"""Single source of truth for the front/back contract version."""

API_VERSION = 1
SUPPORTED_MAJOR = 1


def major(version) -> int:
    """Return the major component of a version value, or 0 when unparsable."""
    try:
        return int(str(version).split(".")[0])
    except (TypeError, ValueError):
        return 0


def compatible(remote_version) -> bool:
    """True when a remote api_version can be consumed by this client."""
    return major(remote_version) == SUPPORTED_MAJOR
