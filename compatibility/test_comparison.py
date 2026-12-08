import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from compare_png import compare, read_png, write_png
from check_configuration import annotate, save_report


class ComparisonTests(unittest.TestCase):
    def test_transparent_rgb_rounding_and_alpha_differences(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            actual, reference, difference = (root / name for name in ("actual.png", "reference.png", "difference.png"))
            write_png(reference, 2, 1, bytes([20, 30, 40, 255, 90, 80, 70, 0]))
            for pixel, expected in (([20, 30, 40, 255], "PASS"),
                                    ([21, 30, 40, 255], "REVIEW"),
                                    ([20, 30, 40, 254], "FAIL"),
                                    ([40, 30, 40, 255], "FAIL")):
                write_png(actual, 2, 1, bytes(pixel + [0, 0, 0, 0]))
                self.assertEqual(compare(actual, reference, difference)["verdict"], expected)
            self.assertEqual(read_png(difference)[:2], (2, 1))

    def test_dimensions_and_corrupt_png(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            a, b = root / "a.png", root / "b.png"
            write_png(a, 1, 1, bytes([0, 0, 0, 255]))
            write_png(b, 2, 1, bytes([0, 0, 0, 255] * 2))
            self.assertEqual(compare(a, b, root / "difference.png")["verdict"], "FAIL")
            content = bytearray(a.read_bytes())
            content[30] ^= 1
            a.write_bytes(content)
            with self.assertRaisesRegex(ValueError, "Damaged"):
                read_png(a)

    def test_observations_preserve_history_and_copy_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            evidence = root / "capture.png"
            write_png(evidence, 1, 1, bytes([0, 0, 0, 255]))
            report = dict(environment={}, checks=[dict(id="ui-folders", status="MANUAL", expected="Hidden", actual="Untested")])
            save_report(root, report)
            annotate(SimpleNamespace(report=root, note="ui-folders", status="FAIL",
                                     actual="Folder was selectable.", evidence=evidence))
            saved = json.loads((root / "compatibility-report.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["status"], "FAIL")
            self.assertEqual(saved["observation_history"][0]["status"], "MANUAL")
            self.assertEqual((root / saved["checks"][0]["evidence"]).read_bytes(), evidence.read_bytes())


if __name__ == "__main__":
    unittest.main()
