import asyncio
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

from tools import blind_evaluation as blind


class TestBlindEvaluation(unittest.TestCase):
    def test_masking_removes_answer_from_analyzer_input(self):
        article = {
            "id": "1",
            "title": "MCA event",
            "description": "Root cause: UPI link degradation",
            "comments": [{"text": "Resolution: replace the cable"}],
            "raw": {
                "root_cause": "UPI link degradation",
                "resolution": "replace the cable",
                "fix_description": "cable replacement verified",
            },
        }
        masked = blind.mask_record(article, "UPI link degradation")
        serialized = str(masked).lower()
        self.assertNotIn("upi link degradation", serialized)
        self.assertEqual(masked["raw"]["root_cause"], "[MASKED ANSWER]")

    def test_evaluate_passes_masked_target_to_analyzer(self):
        candidate = {
            "hsd_id": "1",
            "actual_root_cause": "UPI link degradation",
        }
        result = {
            "report_markdown": (
                "### Evidence\n- MCA bank 4\n"
                "### Next Actions\n1. Capture MC4_STATUS\n"
                "## Contradiction Detector\n- source differs\n"
            ),
            "target": {},
        }
        seen = {}

        class Client:
            async def get_article(self, _hsd_id):
                return {
                    "id": "1", "title": "ticket",
                    "description": "Root cause: UPI link degradation",
                    "raw": {"root_cause": "UPI link degradation"},
                }

        async def analyzer(_hsd_id, *_args, **kwargs):
            seen["target"] = kwargs["target_override"]
            return result

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidates.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=["hsd_id", "actual_root_cause"])
                writer.writeheader()
                writer.writerow(candidate)
            rows = asyncio.run(blind.evaluate_candidates(path, Path(tmp), client=Client(), analyzer=analyzer))
            self.assertEqual(len(rows), 1)
            self.assertNotIn("upi link degradation", str(seen["target"]).lower())
            self.assertIn("MCA bank 4", rows[0]["nexus_evidence_cited"])
            self.assertIn("MC4_STATUS", rows[0]["nexus_next_step"])

    def test_review_sheet_has_all_required_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sheet.csv"
            blind.write_csv([{}], blind.REVIEW_FIELDS, path)
            with path.open(newline="", encoding="utf-8") as handle:
                self.assertEqual(next(csv.reader(handle)), blind.REVIEW_FIELDS)

    def test_aggregate_keeps_four_axes_separate_without_average(self):
        with tempfile.TemporaryDirectory() as tmp:
            sheet = Path(tmp) / "review.csv"
            output = Path(tmp) / "summary.txt"
            row = {field: "" for field in blind.REVIEW_FIELDS}
            row.update({
                "score_owner_correct": "5",
                "score_evidence_sound": "3",
                "score_next_step_useful": "4",
                "score_contradiction_valid": "2",
            })
            blind.write_csv([row], blind.REVIEW_FIELDS, sheet)
            text = blind.aggregate_review_sheet(sheet, output)
            self.assertIn("Owner accuracy: 1/1 scored 4+", text)
            self.assertIn("Evidence soundness: 0/1 scored 4+", text)
            self.assertIn("Next-step usefulness: 1/1 scored 4+", text)
            self.assertIn("Contradiction validity: 0/1 scored 4+", text)
            self.assertIn("no blended or average score", text.lower())
            self.assertNotIn("Average", text)

    def test_candidate_selection_excludes_open_duplicate_no_rca_and_no_attachment(self):
        base = {
            "status": "closed", "root_cause": "UPI link degradation",
            "attachments": [{"id": "a"}], "title": "UPI failure",
        }
        records = [
            {**base, "id": "good"},
            {**base, "id": "open", "status": "open"},
            {**base, "id": "duplicate", "status": "duplicate"},
            {**base, "id": "transferred", "transferred_id": "22"},
            {**base, "id": "no-rca", "root_cause": "unknown"},
            {**base, "id": "no-attachment", "attachments": []},
            {**base, "id": "good"},
        ]
        selected = blind.select_candidates(records)
        self.assertEqual([row["hsd_id"] for row in selected], ["good"])


if __name__ == "__main__":
    unittest.main()
