"""One tokenizer for search and ranking, so both see an issue the same way."""

import re

STOP_WORDS = frozenset(
    """a an and are as at be been but by can cannot could do does doesn for from get gets has have
    how i if in into is isn it its no not of on or should so t that the their there this to use
    used uses using was were what when where which while will with without zephyr""".split()  # noqa: SIM905
)
# CAN is also a bus: in capitals, or as a prefix or path ("can: ...", "drivers/can/").
CAN_BUS = re.compile(r"\bCAN\b|\bcan(?=[:/])")
WORD = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lower-case words. `spi_nrfx_spim` yields itself and its parts; plurals lose their s."""
    tokens: list[str] = []
    for word in WORD.findall(CAN_BUS.sub("canbus", text).lower()):
        parts = word.split("_")
        for token in [word, *parts] if len(parts) > 1 else parts:
            if token in STOP_WORDS or len(token) < 2:
                continue
            plural = len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us"))
            tokens.append(token[:-1] if plural else token)
    return tokens
