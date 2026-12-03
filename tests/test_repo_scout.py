"""Unit tests for multi-language chunking, BM25 localization, show, and test discovery."""
import os
import tempfile
import unittest
from pathlib import Path

from repo_scout.core import is_test_path, tokenize_identifier, workspace_root
from repo_scout.locate import locate_chunks
from repo_scout.show import show_definition
from repo_scout.tests_finder import find_tests


def _make_sample_repo(root: Path) -> None:
    (root / ".git").mkdir()
    (root / "src" / "billing").mkdir(parents=True)
    (root / "web" / "components").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "web" / "__tests__").mkdir(parents=True)

    (root / "src" / "billing" / "taxes.py").write_text(
        '''"""Tax helpers."""

def normalize_region(code: str) -> str:
    return code.strip().upper()


class TaxEngine:
    """Computes GST slabs."""

    def calculate_gst_total(self, amount: float, rate: float = 0.18) -> float:
        if amount < 0:
            raise ValueError("negative amount not allowed")
        return round(amount * (1.0 + rate), 2)
''',
        encoding="utf-8",
    )

    (root / "src" / "billing" / "unrelated.py").write_text(
        '''def format_banner(title: str) -> str:
    return f"=== {title} ==="
''',
        encoding="utf-8",
    )

    (root / "web" / "components" / "InvoiceCard.tsx").write_text(
        '''import React from "react";

// Bracket inside comment should not break span detection: { }
export interface InvoiceProps {
  invoiceId: string;
  total: number;
}

export async function fetchPatientReport(reportId: string): Promise<string> {
  const marker = "{ignore_braces_in_string}";
  if (!reportId) {
    throw new Error("missing reportId");
  }
  return `${marker}:${reportId}`;
}

export const InvoiceSummary = ({ invoiceId, total }: InvoiceProps) => {
  return <div>{invoiceId}: {total}</div>;
};

export class BillingService {
  computeLateFee(daysLate: number): number {
    return daysLate * 25;
  }
}
''',
        encoding="utf-8",
    )

    (root / "tests" / "test_taxes.py").write_text(
        '''from src.billing.taxes import TaxEngine


def test_calculate_gst_total():
    engine = TaxEngine()
    assert engine.calculate_gst_total(100.0) == 118.0
''',
        encoding="utf-8",
    )

    (root / "web" / "__tests__" / "invoice.test.tsx").write_text(
        '''import { InvoiceSummary, fetchPatientReport } from "../components/InvoiceCard";

test("renders InvoiceSummary card", async () => {
  const report = await fetchPatientReport("r-1");
  expect(report).toContain("r-1");
  expect(InvoiceSummary).toBeDefined();
});
''',
        encoding="utf-8",
    )


class TestCoreAndDiscovery(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        _make_sample_repo(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_tokenize_camel_and_snake(self) -> None:
        toks = tokenize_identifier("calculateGstTotal fetch_patient_report")
        self.assertIn("calculategsttotal", toks)
        self.assertIn("calculate", toks)
        self.assertIn("gst", toks)
        self.assertIn("total", toks)
        self.assertIn("patient", toks)
        self.assertIn("report", toks)

    def test_is_test_path_python_and_js(self) -> None:
        self.assertTrue(is_test_path("tests/test_taxes.py"))
        self.assertTrue(is_test_path("pkg/taxes_test.py"))
        self.assertTrue(is_test_path("web/__tests__/invoice.test.tsx"))
        self.assertTrue(is_test_path("web/components/InvoiceCard.spec.ts"))
        self.assertFalse(is_test_path("src/billing/taxes.py"))
        self.assertFalse(is_test_path("web/components/InvoiceCard.tsx"))

    def test_workspace_root_walks_up_to_git(self) -> None:
        nested = self.root / "src" / "billing"
        resolved = workspace_root(cwd=str(nested), explicit=None)
        self.assertEqual(Path(resolved).resolve(), self.root.resolve())

    def test_locate_ranks_python_method(self) -> None:
        res = locate_chunks(
            self.root,
            'ValueError "negative amount not allowed" calculate_gst_total',
            top=5,
        )
        self.assertTrue(res["matches"])
        top = res["matches"][0]
        self.assertEqual(top["path"], "src/billing/taxes.py")
        self.assertEqual(top["symbol"], "TaxEngine.calculate_gst_total")
        self.assertEqual(top["language"], "python")

    def test_locate_supports_typescript_symbols(self) -> None:
        res = locate_chunks(
            self.root,
            "fetchPatientReport missing reportId InvoiceSummary",
            top=5,
        )
        symbols = {m["symbol"]: m for m in res["matches"]}
        self.assertIn("fetchPatientReport", symbols)
        self.assertEqual(symbols["fetchPatientReport"]["language"], "typescript")
        self.assertGreaterEqual(symbols["fetchPatientReport"]["end_line"], 14)

    def test_show_python_and_typescript_definitions(self) -> None:
        py_res = show_definition(self.root, "TaxEngine.calculate_gst_total")
        self.assertEqual(len(py_res["matches"]), 1)
        m = py_res["matches"][0]
        self.assertEqual(m["path"], "src/billing/taxes.py")
        self.assertIn("return round(amount * (1.0 + rate), 2)", "\n".join(m["lines"]))

        ts_res = show_definition(self.root, "fetchPatientReport")
        self.assertEqual(len(ts_res["matches"]), 1)
        ts_m = ts_res["matches"][0]
        self.assertEqual(ts_m["path"], "web/components/InvoiceCard.tsx")
        self.assertIn('throw new Error("missing reportId")', "\n".join(ts_m["lines"]))

        cls_res = show_definition(self.root, "BillingService.computeLateFee")
        self.assertEqual(len(cls_res["matches"]), 1)
        self.assertIn("return daysLate * 25;", "\n".join(cls_res["matches"][0]["lines"]))

    def test_show_rejects_path_escape(self) -> None:
        with self.assertRaises(ValueError):
            show_definition(self.root, "anything", rel_path="../../etc/passwd")

    def test_find_tests_python_and_tsx(self) -> None:
        py_hits = find_tests(self.root, "calculate_gst_total")
        self.assertEqual(py_hits[0]["path"], "tests/test_taxes.py")
        self.assertIn("test_calculate_gst_total", py_hits[0]["cases"])

        ts_hits = find_tests(self.root, "fetchPatientReport")
        self.assertEqual(ts_hits[0]["path"], "web/__tests__/invoice.test.tsx")
        self.assertIn("renders InvoiceSummary card", ts_hits[0]["cases"])


if __name__ == "__main__":
    unittest.main()
