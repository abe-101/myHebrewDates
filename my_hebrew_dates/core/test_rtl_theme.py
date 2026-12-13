"""
Right-to-left pages use Bootstrap's stock RTL build plus rtl-theme.scss. These
tests check that rtl-theme.scss carries every rule our theme changes, and
nothing that depends on direction.
"""

import re
from pathlib import Path

import pytest
import sass

SCSS_DIR = Path(__file__).resolve().parents[1] / "static" / "scss"


def declarations(css: str) -> dict[tuple[str, str], str]:
    """Map (one selector, inside any @media, property) to value."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    found = {}
    selectors: list[str] = []
    text = ""
    for part in re.split(r"([{}])", css):
        if part == "{":
            selectors.append(" ".join(text.split()))
            text = ""
        elif part == "}":
            for declaration in text.split(";"):
                prop, _, value = declaration.partition(":")
                if prop.strip() and selectors:
                    *context, rule = selectors
                    for selector in re.split(r",(?![^(]*\))", rule):
                        key = " | ".join([*context, selector.strip()])
                        found[(key, prop.strip())] = value.strip()
            if selectors:
                selectors.pop()
            text = ""
        else:
            text += part
    return found


@pytest.fixture(scope="module")
def builds():
    def compile_scss(name):
        return declarations(sass.compile(filename=str(SCSS_DIR / name)))

    return {
        "stock": compile_scss("bootstrap/bootstrap.scss"),
        "ours": compile_scss("custom-bootstrap.scss"),
        "rtl_theme": compile_scss("rtl-theme.scss"),
    }


def test_rtl_theme_carries_every_themed_rule(builds):
    stock, ours, rtl_theme = builds["stock"], builds["ours"], builds["rtl_theme"]
    themed = {key: value for key, value in ours.items() if stock.get(key) != value}

    missing = {
        key: value for key, value in themed.items() if rtl_theme.get(key) != value
    }

    assert themed
    assert missing == {}


def test_rtl_theme_sets_nothing_that_depends_on_direction(builds):
    directional = [
        prop
        for _, prop in builds["rtl_theme"]
        if re.search(r"left|right|float|text-align", prop)
    ]

    assert directional == []
