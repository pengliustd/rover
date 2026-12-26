"""Recovery and migration from skills without an existing output or an EDA session."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import rover


class Portable(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory(prefix="Rover 复建 ")
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.output=self.root/"output"
        self.project=self.output/"hardware"
        outputs=patch.multiple(rover,ROOT=self.root,OUTPUT=self.output,PROJECT=self.project)
        outputs.start()
        self.addCleanup(outputs.stop)

    def test_restore_only_skills_in_a_clean_workspace(self):
        rover.portable()
        self.assertFalse(self.output.exists())

    def test_existing_project_is_never_merged_or_rerouted(self):
        pcb=self.project/"Core/pcb/Core.epcb2"
        pcb.parent.mkdir(parents=True)
        pcb.write_bytes(b"edited")
        with patch.object(rover.boards,"LAYOUT",self.root/"absent.json"), patch("solve.save") as route:
            with self.assertRaisesRegex(ValueError,"未覆盖"):
                rover.restore(eda=True,fill=True)
            route.assert_not_called()
        self.assertEqual(pcb.read_bytes(),b"edited")
        self.assertFalse((self.project/"Dock").exists())

    def test_recover_missing_copper_and_keep_existing_files(self):
        self.output.mkdir()
        notes=self.output/"README.md"
        notes.write_bytes(b"local notes")
        track=self.output/"media/rover-90s.srt"
        track.parent.mkdir()
        track.write_bytes(b"local subtitles")
        with patch.object(rover.boards,"LAYOUT",self.root/"absent.json"), patch("solve.save") as route, \
             patch.object(rover,"build") as build, patch.object(rover,"check") as check, \
             patch("validation.render",return_value="generated report") as render, patch("builtins.print"):
            rover.restore(preview=True,fill=True)
            route.assert_called_once_with()
            build.assert_called_once_with(self.project,rover.read(rover.BENCH),True)
            check.assert_called_once_with(self.project,False,True,True)
            render.assert_called_once_with(self.output)
        self.assertEqual(notes.read_bytes(),b"local notes")
        self.assertEqual(track.read_bytes(),b"local subtitles")
        self.assertTrue((self.output/"docs/接口.md").is_file())
        self.assertEqual((self.output/"docs/验证.md").read_bytes(),b"generated report")
        self.assertFalse(list(self.output.rglob("*-drc.json")))

    def test_existing_measurements_are_kept(self):
        report=self.output/"docs/验证.md"
        report.parent.mkdir(parents=True)
        report.write_bytes(b"bench measurements")
        with patch.object(rover.boards,"LAYOUT",self.root/"absent.json"), patch("solve.save"), \
             patch.object(rover,"build"), patch.object(rover,"check") as check, \
             patch("validation.render") as render, patch("builtins.print"):
            rover.restore()
            check.assert_not_called()
            render.assert_not_called()
        self.assertEqual(report.read_bytes(),b"bench measurements")

    def test_rebuilt_board_expires_old_evidence_and_keeps_bench_notes(self):
        import validation
        folder=self.project/"REVIEW_ONLY"
        folder.mkdir(parents=True)
        (folder/"notes.txt").write_bytes(b"keep")
        for name in ("Core","Dock"):
            (self.project/f"{name}-BOM.csv").write_bytes(b"Fit\nyes\n")
            (self.project/f"{name}-drc.json").write_bytes(b"old report")
            for suffix in ("-DRAFT.tsv","-3D.png","-DRAFT.zip"):
                (folder/(name+suffix)).write_bytes(b"stale")
        report=self.output/"docs/验证.md"
        report.parent.mkdir()
        report.write_text("before"+validation.START+"stale"+validation.END+"notes",encoding="utf8")
        rover.expire_review(self.project)
        self.assertFalse(list(self.project.glob("*-drc.json")))
        self.assertEqual([p.name for p in folder.iterdir()],["notes.txt"])
        text=report.read_text(encoding="utf8")
        self.assertTrue(text.startswith("before") and text.endswith("notes"))
        self.assertIn("未运行",text)
        self.assertNotIn("stale",text)

    def test_bad_input_cannot_trigger_automatic_routing(self):
        with patch.object(rover.boards,"LAYOUT",self.root/"absent.json"), patch("solve.save") as route:
            with self.assertRaisesRegex(ValueError,"confirmed"):
                rover.restore(config=rover.BENCH)
            route.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_only_successful_native_project_check_refreshes_documentation(self):
        with patch.object(rover,"reread",return_value={}), patch.object(rover,"inspect") as inspect, \
             patch("validation.refresh") as refresh, patch("builtins.print"):
            inspect.return_value={"failures":[]}
            rover.check(self.project)
            inspect.assert_not_called()
            rover.check("trial",eda=True)
            refresh.assert_not_called()
            inspect.return_value={"failures":["test fault"]}
            with self.assertRaisesRegex(ValueError,"test fault"):
                rover.check(self.project,eda=True)
            refresh.assert_not_called()
            inspect.return_value={"failures":[]}
            rover.check(self.project,preview=True,fill=True)
            refresh.assert_called_once_with(self.output)

    def test_official_skill_copies_detect_changes_and_missing_files(self):
        examples={"easyeda-cli":"scripts/detect-easyeda-cli.ps1",
                  "easyeda-format":"validate-source.js","easyeda-eprj3":"scripts/build.js"}
        self.assertEqual(set(examples),set(rover.EDA_SKILLS))
        for name,relative in examples.items():
            with self.subTest(skill=name):
                copy=shutil.copytree(rover.SKILLS/name,self.root/name,
                                     ignore=shutil.ignore_patterns("node_modules","*.log",".cache"))
                script=copy/relative
                data=script.read_bytes().replace(b"\r\n",b"\n")
                script.write_bytes(data.replace(b"\n",b"\r\n"))
                rover.verify_eda_skill(copy)
                script.write_bytes(b"damaged")
                with self.assertRaisesRegex(ValueError,name):
                    rover.verify_eda_skill(copy)
                script.write_bytes(data)
                moved=script.rename(copy/"same-content-different-path.js")
                with self.assertRaisesRegex(ValueError,name):
                    rover.verify_eda_skill(copy)
                moved.unlink()
                with self.assertRaisesRegex(ValueError,name):
                    rover.verify_eda_skill(copy)
