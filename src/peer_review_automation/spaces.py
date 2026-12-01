"""Peer Review Automation's rules for stray spaces in labels and names.

Both reviews use them. :func:`extra_spaces` finds a plain space at the start
or end of a text, or two in a row; :func:`other_white_space` finds a tab,
line break, non-breaking space or other white space (or an invisible
zero-width character) where a plain space should be; :func:`shown` names
those characters so a finding can show them; :func:`findings` gives an
object's findings. Nothing here reads a file or touches Qt.
"""

import re
import unicodedata

#: The finding types, in the order an object's findings come.
LABEL_SPACES = "Extra spaces in label"
LABEL_WHITE_SPACE = "Tab or other white space in label"
NAME_SPACES = "Extra spaces in name"
NAME_WHITE_SPACE = "Tab or other white space in name"

#: Characters Python doesn't count as white space that show as nothing:
#: zero width space, non-joiner and joiner, word joiner, byte order mark.
ZERO_WIDTH = (
    "\N{ZERO WIDTH SPACE}\N{ZERO WIDTH NON-JOINER}\N{ZERO WIDTH JOINER}"
    "\N{WORD JOINER}\N{ZERO WIDTH NO-BREAK SPACE}"
)
#: Two spaces in a row, but not the two between sentences (right after a
#: full stop, colon or question mark); three or more are always found.
DOUBLE_SPACE = re.compile(r"(?<![.:?])  ")
#: How :func:`shown` names the characters Unicode names oddly or not at all.
NAMES = {
    "\t": "tab",
    "\n": "line break",
    "\r": "carriage return",
    "\x0b": "vertical tab",
    "\x0c": "form feed",
    "\x85": "next line",
    "\N{ZERO WIDTH SPACE}": "zero-width space",
    "\N{ZERO WIDTH NON-JOINER}": "zero-width non-joiner",
    "\N{ZERO WIDTH JOINER}": "zero-width joiner",
    "\N{ZERO WIDTH NO-BREAK SPACE}": "byte order mark",
}


def extra_spaces(text) -> bool:
    """Whether *text* has a plain space at its start or end, or two in a row.

    Two spaces right after a full stop, colon or question mark (between
    sentences) don't count. Blank text, and a cell that isn't text, has none.
    """
    if not _filled(text):
        return False
    return text.startswith(" ") or text.endswith(" ") or bool(DOUBLE_SPACE.search(text))


def other_white_space(text) -> bool:
    """Whether *text* has white space other than a plain space anywhere.

    That is a tab, line break, non-breaking space or other Unicode space, or
    a zero-width character (:data:`ZERO_WIDTH`). Blank text, and a cell that
    isn't text, has none.
    """
    return _filled(text) and any(map(_other, text))


def shown(text: str) -> str:
    """*text* with each tab or other white space named ("for[tab]Extra...")."""
    return "".join(f"[{_name(char)}]" if _other(char) else char for char in text)


def findings(labels=(), names=(), prefix: str = "") -> list:
    """One object's space findings, as (type, details) pairs, in type order.

    *labels* and *names* are the object's (column, text) pairs. A finding
    lists each column whose text breaks its rule, quoted with
    :func:`shown`; a label finding starts with *prefix* (which names the
    object, e.g. "Form Name: F_ECHO | "), a name finding names itself.
    """
    found = []
    for pairs, start, types in (
        (labels, prefix, (LABEL_SPACES, LABEL_WHITE_SPACE)),
        (names, "", (NAME_SPACES, NAME_WHITE_SPACE)),
    ):
        for kind, rule in zip(types, (extra_spaces, other_white_space)):
            broken = [
                f'{column}: "{shown(text)}"' for column, text in pairs if rule(text)
            ]
            if broken:
                found.append((kind, start + " | ".join(broken)))
    return found


def _filled(text) -> bool:
    """Whether *text* is text with something in it but white space.

    Zero-width characters count as white space here, so text of only them,
    like text of only tabs, is blank.
    """
    return isinstance(text, str) and any(
        not (char.isspace() or char in ZERO_WIDTH) for char in text
    )


def _other(char: str) -> bool:
    """Whether *char* is white space other than a plain space, or zero-width."""
    return (char.isspace() and char != " ") or char in ZERO_WIDTH


def _name(char: str) -> str:
    """*char*'s name, lower case ("no-break space"), or its code (U+001F)."""
    if char in NAMES:
        return NAMES[char]
    name = unicodedata.name(char, "")
    return name.lower() if name else f"U+{ord(char):04X}"
