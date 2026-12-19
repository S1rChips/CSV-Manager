"""Version information for CSV Manager."""

from __future__ import annotations


class VersionInfo:
    """Holds and renders the semantic version of the application."""

    MAJOR = 1
    MINOR = 0
    PATCH = 0

    @classmethod
    def string(cls) -> str:
        """Return the full semantic version string."""
        return f"{cls.MAJOR}.{cls.MINOR}.{cls.PATCH}"

    @classmethod
    def user_agent(cls) -> str:
        """Return a user agent fragment for outbound HTTP requests."""
        return f"CSV-Manager/{cls.string()}"


APP_VERSION: str = VersionInfo.string()
