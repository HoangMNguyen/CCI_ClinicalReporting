"""Peer Review Automation's rules for stray spaces and other white space."""

import pytest

from peer_review_automation import spaces

NONE = float("nan")


@pytest.mark.parametrize(
    "text",
    [
        " Vital Signs",
        "ECHO-MUGA ",
        "Grade  4",
        "Primary   Follow-up",
        "Done.   Next",  # Three spaces after a full stop are still a typo.
    ],
)
def test_extra_spaces_are_found(text):
    assert spaces.extra_spaces(text)


@pytest.mark.parametrize(
    "text",
    [
        "Vital Signs",
        "On the same day.  Use the first value",
        "Note:  required",
        "Pregnant?  If yes, specify",
        "",
        "   ",
        NONE,
        4.0,
        "Response for\tExtramedullary Disease",
        "Bone Marrow\t",  # A tab is other white space, not an extra space.
    ],
)
def test_text_without_extra_spaces(text):
    assert not spaces.extra_spaces(text)


@pytest.mark.parametrize(
    "text",
    [
        "Response for\tExtramedullary Disease",
        "Bone Marrow\t",
        "Line one\nline two",
        "Grade\xa04",  # A non-breaking space.
        "Grade\N{EM SPACE}4",  # An em space.
        "Vital\N{ZERO WIDTH SPACE}Signs",  # Not white space to Python.
        "Vital\N{ZERO WIDTH NON-JOINER}Signs",
        "Vital\N{ZERO WIDTH JOINER}Signs",
        "Vital\N{WORD JOINER}Signs",
        "\N{ZERO WIDTH NO-BREAK SPACE}Vital Signs",
    ],
)
def test_other_white_space_is_found(text):
    assert spaces.other_white_space(text)


@pytest.mark.parametrize(
    "text",
    [
        "Vital Signs",
        " Vital  Signs ",
        "",
        "\t \n",
        "\N{ZERO WIDTH SPACE}",  # Only invisible characters: blank.
        "\t\N{ZERO WIDTH SPACE}",
        NONE,
        4.0,
    ],
)
def test_text_without_other_white_space(text):
    """Plain spaces aren't other white space, and blank text has none."""
    assert not spaces.other_white_space(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("for\tExtramedullary", "for[tab]Extramedullary"),
        ("Grade\xa04", "Grade[no-break space]4"),
        ("one\r\ntwo", "one[carriage return][line break]two"),
        ("Vital\N{ZERO WIDTH SPACE}Signs", "Vital[zero-width space]Signs"),
        ("Vital\N{WORD JOINER}Signs", "Vital[word joiner]Signs"),
        ("\N{ZERO WIDTH NO-BREAK SPACE}Signs", "[byte order mark]Signs"),
        ("a\x1fb", "a[U+001F]b"),
        ("Grade  4 ", "Grade  4 "),
    ],
)
def test_shown_names_each_character_that_isnt_a_plain_space(text, expected):
    assert spaces.shown(text) == expected


def test_an_object_s_findings_come_in_type_order_with_each_column_broken():
    found = spaces.findings(
        labels=[("Label", "Grade\t4 "), ("Short Label", "Grade 4"), ("Hint", "x  y")],
        names=[("Item Name", "CL_GRADE "), ("External ID", "CL\xa0GRADE")],
        prefix="Item Name: CL_GRADE | ",
    )

    assert found == [
        (
            "Extra spaces in label",
            'Item Name: CL_GRADE | Label: "Grade[tab]4 " | Hint: "x  y"',
        ),
        (
            "Tab or other white space in label",
            'Item Name: CL_GRADE | Label: "Grade[tab]4 "',
        ),
        ("Extra spaces in name", 'Item Name: "CL_GRADE "'),
        ("Tab or other white space in name", 'External ID: "CL[no-break space]GRADE"'),
    ]


def test_an_object_without_stray_spaces_has_no_findings():
    assert spaces.findings(labels=[("Label", "Grade 4")], names=[("Name", "X")]) == []
