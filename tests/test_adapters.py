"""How the adapters read what a program says when it stops."""
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "adapters"))
import fusion  # noqa: E402
import solidcraft  # noqa: E402

# what solidcraft-cli 0.55.0 to 0.60.0 write to stderr, word for word
UNMEASURED = ("error: 1 body(s) could not be measured, so eval exits with status 1 (the report gives each "
              "body's error; --allow-errors exits 0):\n"
              "  A: the operation failed: SMLib mass properties: solidcore: mass_properties: solidcore failed "
              "(status 1022)\n")
SHELL_REFUSED = ("error: step 3 (solid.shell): invalid input: shell: a wall of 3000 mm does not fit: the kernel "
                 "refuses the offset: a face's surface cannot be extended past its edges as far as the faces "
                 "beside it need to meet it: its length across the side could not be measured to the kernel's "
                 "stop; a wall of 1500 mm builds\n")


class SolidCraftExit(unittest.TestCase):
    def test_a_body_the_tool_cannot_measure_is_built_and_not_valid(self):
        status, msg = solidcraft.classify(1, UNMEASURED)
        self.assertEqual(status, "unmeasured")
        self.assertTrue(msg.startswith("error: 1 body(s) could not be measured, so eval exits with status 1"))

    def test_a_step_error_that_says_could_not_be_measured_is_a_refusal(self):
        status, msg = solidcraft.classify(1, SHELL_REFUSED)
        self.assertEqual(status, "refused")
        self.assertEqual(msg, SHELL_REFUSED.strip())

    def test_a_panic_is_a_crash(self):
        status, _ = solidcraft.classify(101, "thread 'main' panicked at src/x.rs:1:1:\nboom\n")
        self.assertEqual(status, "crash")


class _NsSanitizedWriter:
    """Stands in for the writer Fusion's MCP server puts round sys.stdout on every call."""

    def __init__(self, original):
        self._original = original

    def write(self, s):
        return self._original.write(s)


class FusionScripts(unittest.TestCase):
    def test_the_item_script_compiles(self):
        src = fusion.ITEM % {"module": fusion.MODULE, "stamp": "s", "job": '{"id": "x", "build": []}', "obs": "o.json"}
        compile(src, "item", "exec")
        compile(fusion.INSTALL % {"module": fusion.MODULE, "src": "x = 1", "stamp": "s"}, "install", "exec")

    def test_the_output_wrappers_left_by_earlier_calls_are_skipped(self):
        ns = {}
        exec(fusion.UNWRAP, ns)
        base = io.StringIO()
        w = base
        for _ in range(500):            # one per earlier call: printing through them all overflows
            w = _NsSanitizedWriter(w)
        saved = sys.stdout
        sys.stdout = w
        try:
            ns["_unwrap"]()
            print("seen")
            self.assertIs(vars(sys.stdout)["_original"], base)
        finally:
            sys.stdout = saved
        self.assertEqual(base.getvalue(), "seen\n")


if __name__ == "__main__":
    unittest.main()
