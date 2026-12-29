"""How the adapters read what a program says when it stops."""
import io
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "adapters"))
import fonts  # noqa: E402
import fusion  # noqa: E402
import mitcad  # noqa: E402
import solidcraft  # noqa: E402
import solidworks  # noqa: E402  (the runner; only its worker needs Windows and pywin32)

# what solidcraft-cli 0.55.0 to 0.60.0 write to stderr, word for word
UNMEASURED = ("error: 1 body(s) could not be measured, so eval exits with status 1 (the report gives each "
              "body's error; --allow-errors exits 0):\n"
              "  A: the operation failed: SMLib mass properties: solidcore: mass_properties: solidcore failed "
              "(status 1022)\n")
SHELL_REFUSED = ("error: step 3 (solid.shell): invalid input: shell: a wall of 3000 mm does not fit: the kernel "
                 "refuses the offset: a face's surface cannot be extended past its edges as far as the faces "
                 "beside it need to meet it: its length across the side could not be measured to the kernel's "
                 "stop; a wall of 1500 mm builds\n")


class _MitCadDoc:
    """A document whose queries give the answers set, or raise them."""

    def __init__(self, **answers):
        self.answers = answers

    def bodies(self):
        return [{"uid": "u1", "kind": "solid"}]

    def q(self, query, optional=()):
        a = self.answers[query["query"]]
        if isinstance(a, Exception):
            raise a
        return a


class _MitCadEdges(mitcad.Doc):
    """Two edges and a point where a third has shrunk to nothing."""
    def __init__(self):
        self.asked = []

    def q(self, query, optional=()):
        return [{"name": None}, {"name": "E{1}", "bbox": {"min": [0, 0, 0], "max": [10, 0, 0]}},
                {"name": "E{2}", "bbox": {"min": [0, 5, 0], "max": [10, 5, 0]}}]

    def _distances(self, kind, body, cands):
        self.asked += [it["name"] for _, near in cands for it in near]
        return [[(abs(it["bbox"]["min"][1] - p[1]), it) for it in near] for p, near in cands]


class MitCadPicks(unittest.TestCase):
    def test_an_edge_of_no_length_is_never_asked_for(self):
        doc = _MitCadEdges()
        self.assertEqual(doc.picks("edge", "A", [{"point": ["5", "0", "0"], "margin": "2"}]), ["E{1}"])
        self.assertEqual(doc.asked, ["E{1}"])
        with self.assertRaises(mitcad.Refused):
            doc.picks("edge", "A", [{"point": ["5", "20", "0"], "margin": "2"}])


class MitCadMeasure(unittest.TestCase):
    def test_a_body_the_properties_query_cannot_measure_is_unmeasured(self):
        # what MitCad 0.76.0 and 0.77.0 said of chain.crown.7c812f8d7b
        why = "Body1: physical properties: GeomAdaptor_Surface::EvalD1: evaluation failed"
        obs = mitcad.measure(_MitCadDoc(properties=mitcad.Refused(why)))
        self.assertEqual(obs, {"status": "unmeasured", "bodies": 1, "message": why})

    def test_a_volume_that_is_not_finite_is_unmeasured(self):
        for vol in (None, float("nan"), float("inf")):
            obs = mitcad.measure(_MitCadDoc(properties={"total": {"volume": vol}}))
            self.assertEqual(obs["status"], "unmeasured")
            self.assertNotIn("volume", obs)

    def test_a_measured_body_is_left_to_the_built_row(self):
        obs = mitcad.measure(_MitCadDoc(properties={"total": {"volume": 6.0, "area": 22.0}},
                                        check_geometry={"bodies": [{"valid": True}]}))
        self.assertNotIn("status", obs)
        self.assertEqual((obs["volume"], obs["valid"]), (6.0, True))


class SolidCraftExit(unittest.TestCase):
    def test_a_body_the_tool_cannot_measure_is_unmeasured(self):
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

    def test_a_sheet_left_over_is_neither_counted_nor_a_fault(self):
        data = {"body_count": 2, "total": {"volume_mm3": 10.0, "area_mm2": 99.0, "open_bodies_skipped": 1},
                "bodies": [{"name": "A~sheet", "closed": False, "area_mm2": 5.0},
                           {"name": "A", "closed": True, "volume_mm3": 10.0, "area_mm2": 94.0,
                            "center_of_mass": [1, 2, 3], "bbox": {"min": [0, 0, 0], "max": [2, 4, 6]}}]}
        obs = solidcraft.summarise(data, sheets=True)
        self.assertEqual((obs["bodies"], obs["volume"], obs["area"], obs["valid"]), (1, 10.0, 94.0, True))
        self.assertEqual(obs["names"], ["A~sheet", "A"])
        # without sheets in the recipe an open body is a fault of the body check
        self.assertFalse(solidcraft.summarise(data)["valid"])

    def test_a_stitch_asks_for_the_recipe_tolerance(self):
        (cmd, params), = solidcraft.sheet_commands({"op": "stitch", "name": "A", "bodies": ["W", "B"]}, 0, {})
        self.assertEqual((cmd, params["tolerance"]), ("surface.stitch", 1e-5))

    def test_a_section_distance_undercut_and_short_edges_are_asked_and_read(self):
        def ask(what, **more):
            step = dict({"op": "measure", "what": [what], "body": "A"}, **more)
            (cmd,), read = solidcraft._ask_commands(step), lambda r: solidcraft._one_reply(what, step, r)
            return cmd["command"], cmd["params"], read

        cmd, p, read = ask("section", plane={"point": ["0", "0", "10"], "normal": ["0", "0", "1"]})
        self.assertEqual((cmd, p["plane"], p["bodies"]),
                         ("inspect.section.measure", {"origin": [0, 0, 10], "normal": [0, 0, 1]}, ["A"]))
        self.assertEqual(read({"area_mm2": 5.0, "unmeasured": []})[0], {"section": 5.0})
        self.assertEqual(read({"area_mm2": 5.0, "unmeasured": ["A"]})[0], {})

        cmd, p, read = ask("distance", point=["90", "20", "12.5"])
        self.assertEqual((cmd, p["points"]), ("inspect.distance_to_body", [[90, 20, 12.5]]))
        self.assertEqual(read({"results": [{"distance_mm": 30.0}]})[0], {"distance": 30.0})

        cmd, p, read = ask("undercut", pull=["0", "0", "1"])
        self.assertEqual((cmd, p["setups"]), ("inspect.machinability", [[0, 0, 1], [0, 0, -1]]))
        self.assertEqual(read({"summary": {"undercuts": 3}, "unjudged_faces": []})[0], {"undercut": 3})
        self.assertEqual(read({"summary": {"undercuts": 3}, "unjudged_faces": [7]})[0], {})

        cmd, p, read = ask("short_edges", length="1")
        self.assertEqual((cmd, p["tiny_mm"]), ("inspect.check_body", 1.0))
        edge, other = {"kind": "short_edge"}, {"kind": "sliver_face"}
        self.assertEqual(read({"bodies": [{"body": "A", "findings": [edge, edge, other]}]})[0], {"short_edges": 2})
        self.assertEqual(read({"bodies": [{"body": "A", "findings": []}]})[0], {"short_edges": 0})
        self.assertEqual(read({"bodies": [{"body": "A", "findings": [], "not_checked": ["edges"]}]})[0], {})
        # a list cut off at 200 gives its full number, which is of short edges only if all are
        cut = {"body": "A", "findings": [edge] * 200, "findings_total": 720}
        self.assertEqual(read({"bodies": [cut]})[0], {"short_edges": 720})
        self.assertEqual(read({"bodies": [dict(cut, findings=[edge] * 199 + [other])]})[0], {})

    def test_a_step_after_a_round_trip_names_the_body_read_back(self):
        pk = {"point": ["35", "20", "10"], "margin": "5"}
        st = solidcraft._renamed({"op": "offset_face", "body": "A", "face": pk, "d": "5"}, {"A": "a"})
        self.assertEqual(solidcraft.command(st, ())[1]["body"], "a")
        # a hole's new radius is checked as the face offset it becomes
        st = solidcraft._renamed({"op": "resize_hole", "body": "A", "face": pk, "r": "8"}, {})
        self.assertEqual(solidcraft.command(st, ())[0], "solid.offset_face")
        # a full round is one side, the face to round, the other side, and nothing about size
        st = {"op": "full_round", "body": "A", "middle": {"point": ["60", "20", "3"]},
              "sides": [{"point": ["30", "20", "6"]}, {"point": ["30", "20", "0"]}]}
        cmd, p = solidcraft.command(st, ())
        self.assertEqual((cmd, p["type"], sorted(p)), ("solid.fillet", "full_round", ["body", "faces", "type"]))
        self.assertEqual([tuple(map(float, f)) for f in p["faces"]], [(30, 20, 6), (60, 20, 3), (30, 20, 0)])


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


class SolidWorksMessages(unittest.TestCase):
    ENV = {"USERNAME": "jdoe", "COMPUTERNAME": "WS-7", "USERDOMAIN": "ACME", "USERPROFILE": "C:\\Users\\jdoe"}

    def test_a_path_keeps_only_its_last_part(self):
        msg = 'File "C:\\Users\\jdoe\\repo\\adapters\\solidworks_worker.py", line 9, in item'
        self.assertEqual(solidworks.scrub(msg, self.ENV), 'File "solidworks_worker.py", line 9, in item')
        msg = "Open STEP: C:/Users/jdoe/AppData/Local/Temp/cadexact-sw-1/roundtrip.step was not read"
        self.assertEqual(solidworks.scrub(msg, self.ENV), "Open STEP: roundtrip.step was not read")
        self.assertEqual(solidworks.scrub("at \\\\WS-7\\cad\\a.sldprt", self.ENV), "at a.sldprt")

    def test_the_user_and_machine_are_not_named(self):
        self.assertEqual(solidworks.scrub("jdoe on ws-7 (ACME)", self.ENV),
                         "<username> on <computername> (<userdomain>)")

    def test_what_solidworks_says_is_kept(self):
        msg = "Revolved Cut: Cut-Revolve1: The intended cut does not intersect the model. Please check the sketch."
        self.assertEqual(solidworks.scrub(msg, self.ENV), msg)


class Corpus0110(unittest.TestCase):
    """Text, regions of several outlines, and flat patterns with cut-outs."""
    PLANE = {"point": ["1", "2", "3"], "normal": ["0", "0", "1"], "x": ["1", "0", "0"]}
    SQUARE = [[0, 0], [10, 0], [10, 10], [0, 10]]

    def test_solidcraft_asks_for_text_by_the_font_file_and_the_capitals_height(self):
        st = {"op": "text", "name": "T", "mode": "cut", "target": "A", "plane": self.PLANE, "font": "last-stand.ttf",
              "text": "B8", "cap": "7", "d1": "0", "d2": "0.5"}
        cmds = solidcraft.commands(st, [], 1)
        self.assertEqual([c for c, _ in cmds], ["sketch.create", "sketch.text", "sketch.finish", "solid.extrude"])
        self.assertEqual((cmds[1][1]["text"], cmds[1][1]["height"]), ("B8", 7.0))
        self.assertTrue(os.path.isfile(cmds[1][1]["font"]))
        self.assertEqual(cmds[3][1]["direction"], "negative")

    def test_cut_outs_are_taken_off_the_flat_area(self):
        flat = {"outline": [self.SQUARE], "cutouts": [[[1, 1], [2, 1], [2, 2], [1, 2]], [[5, 4], [6, 5], [5, 6], [4, 5]]],
                "cutout_shapes": [{"segments": [{"line": []}] * 4}, {"circle": {"center": [5, 5], "radius": 1}}]}
        self.assertAlmostEqual(solidcraft._outline_area(flat), 99 - math.pi, 12)
        flat["cutout_shapes"][0] = {"segments": [{"arc": []}]}
        self.assertIsNone(solidcraft._outline_area(flat))

    def test_mitcad_takes_the_letters_and_not_their_counters(self):
        self.assertEqual(mitcad._outlines([{"region": "a", "outline": True}, {"region": "b", "outline": False}]), ["a"])

    def test_a_missing_font_file_stops_the_run(self):
        with self.assertRaises(SystemExit):
            fonts.need([{"build": [{"op": "text", "font": "no-such.ttf"}]}])


if __name__ == "__main__":
    unittest.main()
