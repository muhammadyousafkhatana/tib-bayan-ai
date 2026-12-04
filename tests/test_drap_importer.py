import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.import_drap_smpc_csv import main


class TestDrapImporter(unittest.TestCase):
    def test_imports_product_rows_without_inventing_approved_uses(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "drap.csv"
            output = Path(tmp) / "catalog.json"
            with source.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=[
                    "Product Name", "Composition / Active Ingredients",
                    "Dosage Form", "Registration Number", "SmPC URL", "Manufacturer"
                ])
                writer.writeheader()
                writer.writerow({
                    "Product Name": "Demo Brand 500 mg tablet",
                    "Composition / Active Ingredients": "Example ingredient 500 mg",
                    "Dosage Form": "Tablet",
                    "Registration Number": "123456",
                    "SmPC URL": "https://www.dra.gov.pk/example.pdf",
                    "Manufacturer": "Example Pharma",
                })
            import sys
            old_argv = sys.argv
            try:
                sys.argv = ["import_drap_smpc_csv.py", "--input", str(source), "--output", str(output)]
                main()
            finally:
                sys.argv = old_argv
            records = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["product_name"], "Demo Brand 500 mg tablet")
            self.assertEqual(records[0]["review_status"], "official_source_unreviewed")
            self.assertEqual(records[0]["approved_uses"], "")
            self.assertEqual(records[0]["smpc_url"], "https://www.dra.gov.pk/example.pdf")


if __name__ == "__main__":
    unittest.main()
