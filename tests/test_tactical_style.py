#!/usr/bin/env python3
"""Offline, source-only regression tests; no radio or target compiler needed."""
import importlib.util
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tactical", ROOT / "tools/apply_tactical_style.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
PATCHES = ROOT / "integration/current"


def patch_context(path):
    patch = (PATCHES / "ui-bubble-light-pink.patch").read_text()
    section = next(s for s in patch.split("diff --git ") if s.startswith("a/" + path + " "))
    return "\n".join(line[1:] for line in section.splitlines()
                     if line.startswith((" ", "+")) and not line.startswith("+++")) + "\n"


def luminance(rgb):
    def light(n):
        n /= 255
        return n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4
    return sum(c * light(v) for c, v in zip((.2126, .7152, .0722), rgb))


def contrast(a, b):
    x, y = sorted((luminance(a), luminance(b)))
    return (y + .05) / (x + .05)


class TacticalTests(unittest.TestCase):
    def test_enum_and_menu_append_without_reassigning(self):
        # The base palette patch contains the entire enum and menu arrays.
        # Replay the affected hunks from BOTH later overlays, in build order.
        def hunks(name, path):
            patch = (PATCHES / (name + ".patch")).read_text()
            section = next(s for s in patch.split("diff --git ") if s.startswith("a/" + path + " "))
            for hunk in re.split(r"(?m)^@@.*@@[^\n]*\n", section)[1:]:
                lines = hunk.splitlines()
                yield ("\n".join(line[1:] for line in lines if line.startswith((" ", "-"))) + "\n",
                       "\n".join(line[1:] for line in lines if line.startswith((" ", "+"))) + "\n")

        def prepared(path, token):
            original = next(new for old, new in hunks("ui-bubble-palettes", path) if token in new)
            for name in ("ui-bubble-light-pink", "factory-centered-scroll"):
                for old, new in hunks(name, path):
                    if old in original:
                        if (name == "factory-centered-scroll" and path.endswith("ui_menus.c")
                                and old == "#endif\n};\n" and original.count(old) == 2
                                and "UI_STYLE_FACTORY_CENTERED," in new):
                            # This hunk targets v_style; the immediately following
                            # identical context targets n_style.
                            original = original.replace(old, new, 1)
                        else:
                            original = module.once(original, old, new, name)
            return original

        enum = prepared("core/ui/ui_svc.h", "UI_STYLE_COUNT };")
        menu = prepared("core/ui/ui_menus.c", "static const int16_t v_style[]")
        self.assertIn("UI_STYLE_FACTORY_CENTERED,\n\tUI_STYLE_COUNT", enum)
        self.assertIn('TRX(SET_VALUE_STYLE_FACTORY_CENTERED, "Factory Centered"),', menu)
        revised_enum = module.style_enum(enum)
        revised_menu = module.style_menu(menu)
        self.assertEqual(revised_enum.replace("#if CONFIG_UI_BUBBLES\n\tUI_STYLE_TACTICAL_SLATE,\n#endif\n", ""), enum)
        self.assertEqual(revised_menu.replace("#if CONFIG_UI_BUBBLES\n\tUI_STYLE_TACTICAL_SLATE,\n#endif\n", "").replace(
            '#if CONFIG_UI_BUBBLES\n\tTRN(SET_VALUE_STYLE_TACTICAL_SLATE, "Tactical Slate"),\n#endif\n', ""), menu)
        with self.assertRaises(ValueError):
            module.style_menu(revised_menu)

        # Compile the actual enum and both menu arrays, with bubbles on and off.
        old_enum = re.search(r"enum \{.*?UI_STYLE_COUNT \};", enum, re.S).group()
        old_enum = re.sub(r"\bUI_STYLE_", "OLD_STYLE_", old_enum)
        new_enum = re.search(r"enum \{.*?UI_STYLE_COUNT \};", revised_enum, re.S).group()
        arrays = revised_menu[revised_menu.index("static const int16_t v_style[]"):
                              revised_menu.index("static const int16_t v_theme[]")]
        # Remove outer CONFIG_UI_KAWAII closing directive; the inner guards are retained.
        arrays = arrays.rsplit("#endif", 1)[0]
        names = re.findall(r"\bOLD_STYLE_[A-Z_]+", old_enum)
        names = list(dict.fromkeys(n for n in names if n != "OLD_STYLE_COUNT"))
        harness = """#include <stdint.h>
#include <assert.h>
#include <string.h>
#define UI_STYLE_DEFAULT 0
#define TRN(id,label) label
#define TRX(id,label) label
typedef const char *tr_id_t;
""" + old_enum + "\n" + new_enum + "\n" + arrays + "\n"
        for name in names:
            if name.startswith("OLD_STYLE_BUBBLE_"):
                harness += "#if CONFIG_UI_BUBBLES\n"
            harness += f"_Static_assert((int){name}==(int){name.replace('OLD_STYLE_', 'UI_STYLE_')}, \"saved ID changed\");\n"
            if name.startswith("OLD_STYLE_BUBBLE_"):
                harness += "#endif\n"
        harness += """int main(void) {
    unsigned n = sizeof v_style / sizeof v_style[0];
    assert(n == sizeof n_style / sizeof n_style[0]);
#if CONFIG_UI_BUBBLES
    assert(UI_STYLE_TACTICAL_SLATE == OLD_STYLE_COUNT);
    assert(n == OLD_STYLE_COUNT + 1 && v_style[n-1] == UI_STYLE_TACTICAL_SLATE);
    assert(strcmp(n_style[n-1], "Tactical Slate") == 0);
#else
    assert(n == OLD_STYLE_COUNT && v_style[n-1] == UI_STYLE_FACTORY_CENTERED);
#endif
    return 0;
}
"""
        # The two different enum types are intentionally compared as integer IDs.
        harness = harness.replace("UI_STYLE_TACTICAL_SLATE == OLD_STYLE_COUNT", "(int)UI_STYLE_TACTICAL_SLATE == (int)OLD_STYLE_COUNT")
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / "menu.c", Path(tmp) / "menu"
            c.write_text(harness)
            for enabled in (0, 1):
                subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                f"-DCONFIG_UI_BUBBLES={enabled}", str(c), "-o", str(exe)], check=True)
                subprocess.run([str(exe)], check=True)

    def test_patched_renderer_and_test_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("ui-bubble-palettes", "ui-bubble-light-pink", "zone-history-reception",
                         "ui-bubble-channels", "factory-centered-scroll", "radio-issues-dec14"):
                subprocess.run(["git", "apply", "--include=core/ui/custom_ui.inc",
                                str(PATCHES / (name + ".patch"))], cwd=tmp, check=True)
            original = (Path(tmp) / "core/ui/custom_ui.inc").read_text()
            modified = module.style_renderer(original)
        self.assertIn("case UI_STYLE_TACTICAL_SLATE:", modified)
        self.assertEqual(modified.count("cu_bubble(mx + 8, my + 26, mw - 16, 44, 3, CU_SEL)"), 1)
        self.assertEqual(modified.count("cu_bubble(left + 8, CU_BODY_Y + 32, width - 16, 46, 3, CU_SEL)"), 1)
        self.assertIn('case RS_TX_DENIED: word = TR(TOP_STATE_NO_TX, "NO TX")', modified)
        self.assertIn("cu_strip(v, s, v->state, NULL);", modified)
        self.assertIn("CU_CENTER, inner);", modified)
        self.assertIn("UI_STYLE_TACTICAL_SLATE", module.style_tests(patch_context("tests/host/uiFlowTest.c")))
        # Independently compile the real modified palette + panel primitives in a tiny host harness.
        palette = modified[modified.index("static void cu_pal(void)"):modified.index("// ---- drawing primitives")]
        panel = modified[modified.index("static int cu_isqrt"):modified.index("// An outlined bubble")]
        selector = modified[modified.index("static bool custom_ui_enabled(void)"):modified.index("#define cu_p")]
        # Enumerate the actual order, not occurrence order in the renderer.
        style_names = "UI_STYLE_BUBBLE_PINK UI_STYLE_RADIOFOUNDRY UI_STYLE_CENTERED UI_STYLE_FACTORY UI_STYLE_PINK UI_STYLE_BUBBLE_TAN UI_STYLE_BUBBLE_OLIVE UI_STYLE_BUBBLE_NAVY UI_STYLE_BUBBLE_DARK UI_STYLE_BUBBLE_PURPLE UI_STYLE_BUBBLE_BLUE UI_STYLE_BUBBLE_GRAY UI_STYLE_BUBBLE_GREEN UI_STYLE_BUBBLE_SKY UI_STYLE_BUBBLE_LIGHT_PINK UI_STYLE_FACTORY_CENTERED UI_STYLE_TACTICAL_SLATE".split()
        palette_members = sorted(set(re.findall(r"cu_p\.([a-z_]+)", palette)))
        harness = r"""
#include <stdint.h>
#include <assert.h>
#include <stdbool.h>
typedef uint16_t color_t;
#define RGB565(r,g,b) ((color_t)((((r)>>3)<<11)|(((g)>>2)<<5)|((b)>>3)))
#define CU_WHITE RGB565(255,255,255)
#define CU_GREEN RGB565(34,163,34)
#define CU_ONCOL RGB565(35,35,31)
#define CU_BG cu_p.paper
"""
        harness += "enum {" + ",".join(style_names) + "}; static int ui_style;\n"
        harness += "static struct { color_t " + ",".join(palette_members) + "; } cu_p;\n"
        harness += """
static int fills;
static void gfx_fill(int x,int y,int w,int h,color_t c) {
  (void)c; assert(x>=0 && y>=0 && w>=0 && h>=0 && x+w<=220 && y+h<=310); fills++;
}
"""
        harness += "enum { UI_THEME_DARK, UI_THEME_LIGHT }; static int ui_theme; static bool ui_style_available(void) { return true; }\n"
        harness += selector + palette + panel + """
int main(void) {
  ui_style=UI_STYLE_FACTORY_CENTERED; assert(!custom_ui_enabled());
  ui_style=UI_STYLE_TACTICAL_SLATE; assert(custom_ui_enabled()); cu_pal();
  assert(cu_p.paper==RGB565(16,27,35));
  assert(cu_p.box==RGB565(37,57,71));
  assert(cu_p.sel==RGB565(218,226,189));
  cu_bubble(11,65,198,44,10,cu_p.sel);
  assert(fills==7);
  ui_style=UI_STYLE_BUBBLE_LIGHT_PINK; cu_pal();
  assert(cu_p.box==RGB565(250,213,232));
  return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / "palette_test.c"
            exe = Path(tmp) / "palette_test"
            c.write_text(harness)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(c), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

    def test_contrast(self):
        palette = module.PALETTE
        self.assertIn("RGB565(218, 226, 189)", palette)
        for fg, bg in [
            ((235, 243, 232), (37, 57, 71)),
            ((174, 200, 210), (37, 57, 71)),
            ((23, 36, 28), (218, 226, 189)),
            ((23, 36, 28), (110, 221, 153)),
            ((255, 192, 95), (37, 57, 71)),
        ]:
            self.assertGreater(contrast(fg, bg), 4.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
