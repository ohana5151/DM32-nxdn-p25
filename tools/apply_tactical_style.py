#!/usr/bin/env python3
"""Add the independent Tactical Slate visual style to the prepared ec37333f tree.

Runs after the fork's upstream overlays and before UI catalogs/assets are generated.
No radio access, firmware flashing, or RF configuration changes.
"""
from pathlib import Path
import argparse

STYLE = "UI_STYLE_TACTICAL_SLATE"
PALETTE = """\tcase UI_STYLE_TACTICAL_SLATE:
\t\tcu_p.paper = RGB565(16, 27, 35);
\t\tcu_p.box = RGB565(37, 57, 71);
\t\tcu_p.tan = cu_p.heard = RGB565(235, 243, 232);
\t\tcu_p.ink = RGB565(23, 36, 28);
\t\tcu_p.dim = RGB565(174, 200, 210);
\t\tcu_p.line = RGB565(110, 135, 145);
\t\tcu_p.sel = RGB565(218, 226, 189);
\t\tcu_p.tag = cu_p.box;
\t\tcu_p.tag_line = cu_p.sel;
\t\tcu_p.tag_ink = cu_p.tan;
\t\tcu_p.rx = RGB565(110, 221, 153);
\t\tcu_p.rxink = cu_p.ink;
\t\tcu_p.edit = cu_p.warn = RGB565(255, 192, 95);
\t\tbreak;
"""


def once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected one exact match, got {count}")
    return source.replace(old, new, 1)


def style_enum(text: str) -> str:
    # Factory Centered was appended after the Bubble block by a later overlay.
    # Append Slate after it, retaining ALL prior stored numeric IDs.
    return once(text, "\tUI_STYLE_FACTORY_CENTERED,\n\tUI_STYLE_COUNT",
                "\tUI_STYLE_FACTORY_CENTERED,\n#if CONFIG_UI_BUBBLES\n"
                "\tUI_STYLE_TACTICAL_SLATE,\n#endif\n\tUI_STYLE_COUNT", "style enum")


def style_menu(text: str) -> str:
    text = once(text, "\tUI_STYLE_FACTORY_CENTERED,\n};",
                "\tUI_STYLE_FACTORY_CENTERED,\n#if CONFIG_UI_BUBBLES\n"
                "\tUI_STYLE_TACTICAL_SLATE,\n#endif\n};", "style value")
    return once(text, '\tTRX(SET_VALUE_STYLE_FACTORY_CENTERED, "Factory Centered"),\n};',
                '\tTRX(SET_VALUE_STYLE_FACTORY_CENTERED, "Factory Centered"),\n'
                '#if CONFIG_UI_BUBBLES\n'
                '\tTRN(SET_VALUE_STYLE_TACTICAL_SLATE, "Tactical Slate"),\n#endif\n};', "style label")


def style_renderer(text: str) -> str:
    text = once(text, "ui_style <= UI_STYLE_BUBBLE_LIGHT_PINK))",
                "ui_style <= UI_STYLE_BUBBLE_LIGHT_PINK) || ui_style == UI_STYLE_TACTICAL_SLATE)",
                "style enable range")
    text = once(text, "\tcase UI_STYLE_BUBBLE_LIGHT_PINK:\n",
                PALETTE + "\tcase UI_STYLE_BUBBLE_LIGHT_PINK:\n", "palette")
    # Industrial panels with subtle corners; retain small control/icon geometry.
    text = once(text,
                "\tif (w <= 0 || h <= 0)\n\t\treturn;\n\tif (r > h / 2)",
                "\tif (w <= 0 || h <= 0)\n\t\treturn;\n"
                "\tif (ui_style == UI_STYLE_TACTICAL_SLATE && w >= 60 && h >= 24 && r > 3)\n"
                "\t\tr = 3;\n\tif (r > h / 2)", "panel radius")
    # On the full renderer keep the calling station and RX activity colors intact.
    text = once(text,
                "\t\tcu_text_px(40, cx, my + 48, frame->up, rx ? CU_RXC : CU_TAN, CU_CENTER, inner);",
                "\t\tif (ui_style == UI_STYLE_TACTICAL_SLATE && !rx) {\n"
                "\t\t\tcu_bubble(mx + 8, my + 26, mw - 16, 44, 3, CU_SEL);\n"
                "\t\t\tcu_text_px(40, cx, my + 48, frame->up, CU_INK, CU_CENTER, inner);\n"
                "\t\t} else\n"
                "\t\t\tcu_text_px(40, cx, my + 48, frame->up, rx ? CU_RXC : CU_TAN, CU_CENTER, inner);",
                "full Home channel name")
    # The P25 Phase 2 build uses the compact renderer; retain all existing rows.
    text = once(text,
                "\tcu_text_px(40, center, CU_BODY_Y + 55, v->vfo ? frame->buf : v->ch.name, CU_TAN, CU_CENTER, width - 20);",
                "\tif (ui_style == UI_STYLE_TACTICAL_SLATE) {\n"
                "\t\tcu_bubble(left + 8, CU_BODY_Y + 32, width - 16, 46, 3, CU_SEL);\n"
                "\t\tcu_text_px(40, center, CU_BODY_Y + 55, v->vfo ? frame->buf : v->ch.name, CU_INK, CU_CENTER, width - 20);\n"
                "\t} else\n"
                "\t\tcu_text_px(40, center, CU_BODY_Y + 55, v->vfo ? frame->buf : v->ch.name, CU_TAN, CU_CENTER, width - 20);",
                "compact Home channel name")
    return text


def style_tests(text: str) -> str:
    return once(text, "\t\tUI_STYLE_BUBBLE_GREEN, UI_STYLE_BUBBLE_SKY, UI_STYLE_BUBBLE_LIGHT_PINK,",
                "\t\tUI_STYLE_BUBBLE_GREEN, UI_STYLE_BUBBLE_SKY, UI_STYLE_BUBBLE_LIGHT_PINK,\n"
                "\t\tUI_STYLE_TACTICAL_SLATE,", "host style test cases")


def apply(tree: Path) -> None:
    targets = {
        "core/ui/ui_svc.h": style_enum,
        "core/ui/ui_menus.c": style_menu,
        "core/ui/custom_ui.inc": style_renderer,
        "tests/host/uiFlowTest.c": style_tests,
    }
    # Resolve and validate every source anchor before writing anything.
    updates = {tree / name: edit((tree / name).read_text()) for name, edit in targets.items()}
    for path, content in updates.items():
        path.write_text(content)
    print("Added Tactical Slate: existing visual-style IDs and all radio/codeplug structures unchanged.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prepared_tree", type=Path)
    apply(p.parse_args().prepared_tree)
