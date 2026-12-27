from dataclasses import dataclass


@dataclass(frozen=True)
class Issue:
    """An incoming issue. Everything in it was written by a stranger, so it is only ever data."""

    title: str
    body: str = ""
    number: int | None = None
    url: str | None = None

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.body}".strip()


@dataclass(frozen=True)
class PastIssue:
    """A fixed issue whose areas are known from the files its fix changed."""

    number: int
    title: str
    areas: tuple[str, ...]
    platforms: tuple[str, ...]
    fix_commit: str
    fix_subject: str

    @property
    def url(self) -> str:
        return f"https://github.com/zephyrproject-rtos/zephyr/issues/{self.number}"


@dataclass(frozen=True)
class DocPage:
    path: str
    title: str
    url: str
    text: str
    areas: tuple[str, ...]


@dataclass(frozen=True)
class AreaProfile:
    """What the maintainers file says about an area: its names and the paths it owns."""

    label: str
    names: tuple[str, ...]
    paths: tuple[str, ...]
