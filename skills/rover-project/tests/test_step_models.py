"""Check component proxy geometry independently of the EDA model library."""
from collections import Counter
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rover-eda/scripts"))
import boards
import step_models
import project
from readback import assembly


class StepModels(unittest.TestCase):
    def test_missing_native_model_or_wrong_bom_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            project.generate(root,"Dock")
            self.assertEqual(assembly(root,"Dock"),sum(p.fit for p in boards.dock()[2]))
            pcb=root/"Dock/pcb/Dock.epcb2"
            data=pcb.read_text(encoding="utf8")
            pcb.write_text(data.replace('"3D Model":','"Missing":',1),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"3D"):
                assembly(root,"Dock")
            pcb.write_text(data,encoding="utf8")
            bom=root/"Dock-BOM.csv"
            bom.write_text(bom.read_text(encoding="utf-8-sig").replace(",yes,",",no,",1),encoding="utf-8-sig")
            with self.assertRaisesRegex(ValueError,"BOM"):
                assembly(root,"Dock")

    def test_fitted_parts_have_closed_coloured_solids(self):
        parts = [p for d in boards.boards().values() for p in d["board"][2]]
        models = {}
        for p in parts:
            stem = step_models.model(p)
            self.assertEqual(bool(stem), p.fit, p.ref)
            if stem:
                models[stem] = p
        with tempfile.TemporaryDirectory() as tmp:
            step_models.generate(tmp, parts)
            self.assertEqual({path.stem for path in Path(tmp).glob("*.step")}, set(models))
            for name, p in models.items():
                with self.subTest(model=name):
                    data = (Path(tmp) / f"{name}.step").read_text(encoding="ascii")
                    self.assertTrue(data.endswith("END-ISO-10303-21;\n"))
                    self.assertIn("SI_UNIT(.MILLI.,.METRE.)", data)
                    self.assertGreater(data.count("FACETED_BREP("), 1)
                    self.assertEqual(data.count("STYLED_ITEM("), data.count("FACETED_BREP("))
                    xyz = re.findall(r"CARTESIAN_POINT\('',\(([^)]+)\)", data)
                    self.assertAlmostEqual(max(float(s.split(",")[2]) for s in xyz),
                                           step_models.height(p))
                    # Every directed edge needs an opposite edge on a neighbouring face.
                    edges = Counter()
                    for loop in re.findall(r"POLY_LOOP\('',\(([^)]+)\)", data):
                        points = loop.split(",")
                        self.assertGreaterEqual(len(set(points)), 3)
                        edges.update(zip(points, points[1:]+points[:1]))
                    self.assertTrue(edges)
                    self.assertTrue(all(a != b and edges[b,a] == n for (a,b),n in edges.items()))

    def test_straight_cable_uses_matching_vertical_jst_at_both_ends(self):
        core, dock = [next(p for p in d["board"][2] if p.ref == "J1")
                      for d in boards.boards().values()]
        self.assertEqual(core.package, dock.package)
        self.assertEqual(step_models.model(core), "XH5")
        self.assertEqual(step_models.model(core), step_models.model(dock))
        self.assertEqual(step_models.height(core), step_models.height(dock))
