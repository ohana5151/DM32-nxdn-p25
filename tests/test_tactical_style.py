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
        original = patch_context("core/ui/ui_svc.h")
        revised = module.style_enum(original)
        self.assertEqual(revised.replace("\tUI_STYLE_TACTICAL_SLATE,\n", ""), original)
        original = patch_context("core/ui/ui_menus.c")
        revised = module.style_menu(original)
        self.assertEqual(revised.replace("\tUI_STYLE_TACTICAL_SLATE,\n", "").replace(
            '\tTRN(SET_VALUE_STYLE_TACTICAL_SLATE, "Tactical Slate"),\n', ""), original)
        self.assertEqual(revised.count("UI_STYLE_TACTICAL_SLATE"), 1)
        with self.assertRaises(ValueError):
            module.style_menu(revised)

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
        style_names = list(dict.fromkeys(re.findall(r"UI_STYLE_[A-Z_]+", palette + panel)))
        palette_members = sorted(set(re.findall(r"cu_p\.([a-z_]+)", palette)))
        harness = r"""
#include <stdint.h>
#include <assert.h>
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
        harness += palette + panel + """
int main(void) {
  ui_style=UI_STYLE_TACTICAL_SLATE; cu_pal();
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
