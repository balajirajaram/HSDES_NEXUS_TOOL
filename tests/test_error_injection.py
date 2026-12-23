"""Tests for Error Injection and RAS recovery awareness in NEXUS."""

import unittest
from app import analyzer
from app.error_injection import (
    detect_injection,
    correlate_injection,
    render_injection_section,
    load_injection_registry,
)
from tools import bulk_query_analysis as bulk


class TestErrorInjectionAwareness(unittest.TestCase):

    def test_registry_loads(self):
        reg = load_injection_registry()
        self.assertIn("frameworks", reg)
        self.assertIn("injecting_test_suites", reg)
        self.assertIn("expected_behaviors", reg)

    def test_apei_einj_and_fisher_metadata_extraction(self):
        log_text = (
            "Linux version 6.8.0\n"
            "APEI EINJ is enabled\n"
            "APEI EINJ module load with 7 available injections\n"
            "fisher: error injection workload exerciser\n"
            "fisher: version: 1.2434.0\n"
            "# 4/57 = 7% (error 0/0) T:00:01:23 < R:00:15:42\n"
            "PRNG seed = 0x6219f2089552e7bf10481234abcd5678\n"
            "# metadata: {'fisher_version': '1.2434.0', 'error_type': 'memory-uncorrectable-non-fatal', "
            "'virt_addr': '0x7f47eb22b780', 'phys_addr': '0x30570c98780', 'ip': '0x7f553c6b9272', "
            "'size': 'DWORD BCST', 'instruction': 'vfmadd231ps zmm27,zmm1,DWORD BCST'}\n"
        )
        target = {"title": "[Cluster][GNR B0] ras-unified test execution", "tag": "Cluster_Pipeline/ras-unified"}
        rec = detect_injection(log_text, target)

        self.assertTrue(rec["injection_detected"])
        self.assertEqual(rec["injection_framework"], "fisher 1.2434.0 via APEI EINJ")
        self.assertEqual(rec["injected_error_type"], "memory-uncorrectable-non-fatal")
        self.assertEqual(rec["injected_phys_addr"], "0x30570c98780")
        self.assertEqual(rec["injected_virt_addr"], "0x7f47eb22b780")
        self.assertEqual(rec["consuming_instruction"], "vfmadd231ps zmm27,zmm1,DWORD BCST")
        self.assertEqual(rec["operand_size"], "DWORD BCST")
        self.assertEqual(rec["instruction_pointer"], "0x7f553c6b9272")
        self.assertEqual(rec["test_suite"], "ras-unified")
        self.assertEqual(rec["subtest_progress"], "4 of 57 (7%)")
        self.assertEqual(rec["prng_seed"], "0x6219f2089552e7bf10481234abcd5678")

    def test_exact_hsd_16031736237_metadata_line(self):
        line = (
            "# metadata: {'fisher_version': '1.2434.0', 'error_type': 'memory-uncorrectable-non-fatal', "
            "'virt_addr': '0x7f47eb22b780', 'phys_addr': '0x30570c98780', 'ip': '0x7f553c6b9272', "
            "'size': 'DWORD BCST', 'instruction': 'vfmadd231ps zmm27,zmm1,DWORD BCST'}"
        )
        rec = detect_injection(line)
        self.assertTrue(rec["injection_detected"])
        self.assertEqual(rec["injected_phys_addr"], "0x30570c98780")
        self.assertEqual(rec["injected_error_type"], "memory-uncorrectable-non-fatal")

    def test_log_without_injection_markers(self):
        log_text = "System booted normally.\nKernel started.\nTask completed.\n"
        rec = detect_injection(log_text)
        self.assertFalse(rec["injection_detected"])
        corr = correlate_injection(rec, log_text=log_text)
        self.assertEqual(corr["correlation_status"], "")
        sec = render_injection_section(rec, corr)
        self.assertEqual(sec, "")

    def test_undetermined_correlation_resolving_command(self):
        inj = {
            "injection_detected": True,
            "injection_framework": "APEI EINJ",
            "injected_phys_addr": "0x30570c98780",
            "injected_error_type": "memory-uncorrectable-non-fatal",
            "consuming_instruction": "vfmadd231ps",
        }
        decoded = {
            "evidence": {
                "mc_status": {"bank": "13", "bank_unit": "MCCHAN0", "status": "0x8c000042000800c0"}
            }
        }
        corr = correlate_injection(inj, decoded=decoded, log_text="some log")
        self.assertEqual(corr["correlation_status"], "INJECTION_CORRELATION_UNDETERMINED")
        self.assertIn("0x30570c98780", corr["resolving_command"])
        sec = render_injection_section(inj, corr)
        self.assertIn("INJECTION_CORRELATION_UNDETERMINED", sec)
        self.assertIn("sv.sockets.uncore.mca.address_decode(0x30570c98780)", sec)

    def test_ucna_injection_with_hang_reports_deviation(self):
        inj = {
            "injection_detected": True,
            "injection_framework": "fisher 1.2434.0 via APEI EINJ",
            "injected_phys_addr": "0x30570c98780",
            "injected_error_type": "memory-uncorrectable-non-fatal",
            "consuming_instruction": "vfmadd231ps",
        }
        log_text = "Kernel panic - not syncing: Fatal machine check\nSystem hung"
        corr = correlate_injection(inj, decoded={}, log_text=log_text)
        self.assertEqual(corr["behavior_verdict"], "DEVIATION")
        self.assertIn("DEVIATION from expected RAS behavior", corr["behavior_note"])
        sec = render_injection_section(inj, corr)
        self.assertIn("DEVIATION", sec)
        self.assertIn("consuming process receives SIGBUS", sec)

    def test_report_and_scoring_unchanged_by_injection_detection(self):
        # Ensure that running analyze on a target with injection preserves verdict/confidence scoring rules
        target = {
            "id": "16031736237",
            "title": "[GNR] ras-unified memory-uncorrectable-non-fatal hang",
            "full_text": (
                "APEI EINJ is enabled\n"
                "# metadata: {'fisher_version': '1.2434.0', 'error_type': 'memory-uncorrectable-non-fatal', "
                "'virt_addr': '0x7f47eb22b780', 'phys_addr': '0x30570c98780', 'ip': '0x7f553c6b9272', "
                "'size': 'DWORD BCST', 'instruction': 'vfmadd231ps zmm27,zmm1,DWORD BCST'}\n"
                "Kernel panic - not syncing: Fatal exception\n"
            ),
        }
        lines = []
        decoded = {
            "evidence": {
                "mc_status": {"status": "0x8c000042000800c0", "mscod": "0x0008", "mcacod": "0x00C0",
                              "bank": "13", "bank_unit": "HSF", "decode": "UNCORRECTABLE_DATA_ERROR"},
                "sockets": ["0"],
                "status_flags": {"VAL": True, "UC": False, "PCC": False, "EN": True},
            },
            "ierr_table": [],
            "boot_flow": {"reached_os": True},
            "mca": {"uncorrected": False, "headline": "UNCORRECTABLE_DATA_ERROR"},
            "hypotheses": [{"severity": "high", "text": "Corrected machine-check (MCA)."}],
        }
        lf = {
            "decoded": decoded, "lines_scanned": 100, "signatures": [],
            "injection": detect_injection(target["full_text"], target),
            "injection_correlation": correlate_injection(
                detect_injection(target["full_text"], target),
                decoded=decoded, log_text=target["full_text"]
            ),
        }
        analyzer._render_causality_sections(
            lines, target, lf, {"confidence": "Low", "matches": []}, None,
            analyzer._audit_root_cause_evidence(target, lf, {"confidence": "Low", "matches": []}, [])
        )
        report = "\n".join(lines)
        self.assertIn("## Error Injection & RAS Recovery Analysis", report)
        self.assertIn("0x30570c98780", report)
        self.assertIn("vfmadd231ps", report)
        self.assertIn("DEVIATION", report)

    def test_bulk_queue_injection_columns(self):
        log_text = (
            "APEI EINJ is enabled\n"
            "# metadata: {'fisher_version': '1.2434.0', 'error_type': 'memory-uncorrectable-non-fatal', "
            "'virt_addr': '0x7f47eb22b780', 'phys_addr': '0x30570c98780', 'ip': '0x7f553c6b9272', "
            "'size': 'DWORD BCST', 'instruction': 'vfmadd231ps'}\n"
        )
        inj_info = detect_injection(log_text)
        inj_corr = correlate_injection(inj_info, log_text=log_text)
        result = {
            "report_markdown": "## Error Injection & RAS Recovery Analysis\n- **Injection Framework:** fisher\n",
            "target": {},
            "log_findings": {
                "decoded": {},
                "injection": inj_info,
                "injection_correlation": inj_corr,
            },
        }
        row = bulk._row_from_result("1", result, "hsd_1.html", record={})
        self.assertEqual(row["injection_detected"], "Y")
        self.assertEqual(row["injected_error_type"], "memory-uncorrectable-non-fatal")
        self.assertEqual(row["injection_correlation"], "INJECTION_CORRELATION_UNDETERMINED")
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertIn("error injection", row["review_reason"])

    def test_direct_address_comparison_consumed(self):
        inj = {
            "injection_detected": True,
            "injection_framework": "fisher",
            "injected_phys_addr": "0x30570c98780",
            "injected_error_type": "memory-uncorrectable-non-fatal",
        }
        decoded = {
            "evidence": {
                "mc_status": {"bank": "20", "bank_unit": "DDR_MCCHAN7"},
                "mc_addr": "0x30570c98780",
            }
        }
        corr = correlate_injection(inj, decoded=decoded, log_text="some log")
        self.assertEqual(corr["correlation_status"], "INJECTED_ERROR_CONSUMED")
        self.assertIn("matches the injected address", corr["correlation_explanation"])

    def test_direct_address_comparison_spontaneous_mismatch(self):
        inj = {
            "injection_detected": True,
            "injection_framework": "fisher",
            "injected_phys_addr": "0x30570c98780",
            "injected_error_type": "memory-uncorrectable-non-fatal",
        }
        decoded = {
            "evidence": {
                "mc_status": {"bank": "20", "bank_unit": "DDR_MCCHAN7"},
                "mc_addr": "0x4007f8ae2c0",
            }
        }
        corr = correlate_injection(inj, decoded=decoded, log_text="some log")
        self.assertEqual(corr["correlation_status"], "SPONTANEOUS_ERROR_SEPARATE_FROM_INJECTION")
        self.assertIn("does NOT match the injected address", corr["correlation_explanation"])

    def test_cross_run_same_channel_different_addresses(self):
        from app.error_injection import correlate_cross_run
        text = (
            "Run 1: Skt = 0x1, McBank = 20, MC status 0x8C000042000800C0, MC ADDR 0x00000300acf338c0\n"
            "Run 2: Skt = 0x1, McBank = 20, MC status 0x8C000042000800C0, MC ADDR 0x000004007f8ae2c0\n"
        )
        target = {"family": "GNR", "description": text}
        cr = correlate_cross_run(text, target, product="GNR")
        self.assertTrue(cr["cross_run_channel_repeat"])
        self.assertIn("DIFFERENT physical addresses", cr["repeat_channel_desc"])
        self.assertIn("0x00000300acf338c0", cr["repeat_channel_desc"])
        self.assertIn("0x000004007f8ae2c0", cr["repeat_channel_desc"])

    def test_cross_run_same_first_error_source(self):
        from app.error_injection import correlate_cross_run
        text = (
            "Crashdump 1: First error source: 0x502c -> compute1:core_coregp.0.cpucore.108\n"
            "Crashdump 2: First error source: 0x502c -> compute1:core_coregp.0.cpucore.108\n"
        )
        cr = correlate_cross_run(text)
        self.assertTrue(cr["same_first_error_source"])
        self.assertIn("0x502c", cr["first_error_desc"])
        self.assertIn("cpucore.108", cr["first_error_desc"])

    def test_cross_run_persistence_after_intervention(self):
        from app.error_injection import correlate_cross_run
        target = {
            "comments_structured": [
                {"text": "We reseated DIMM A1 and swapped slots. Rerun failed again on bank 20."}
            ]
        }
        text = "McBank = 20, MC ADDR 0x00000300acf338c0"
        cr = correlate_cross_run(text, target=target)
        self.assertTrue(cr["persistence_after_intervention"])
        self.assertIn("reseat", cr["persistence_desc"])

    def test_bulk_queue_cross_run_flags(self):
        from app.error_injection import correlate_cross_run
        text = (
            "Run 1: MC20_ADDR 0x00000300acf338c0\n"
            "Run 2: MC20_ADDR 0x000004007f8ae2c0\n"
        )
        target = {
            "family": "Granite Rapids",
            "comments_structured": [{"text": "Reseated DIMM and rerun failed on bank 20"}]
        }
        cr = correlate_cross_run(text, target=target, product="GNR")
        result = {
            "report_markdown": "## RCA\n",
            "target": target,
            "log_findings": {
                "decoded": {},
                "cross_run": cr,
            },
        }
        row = bulk._row_from_result("1", result, "hsd_1.html", record={})
        self.assertEqual(row["cross_run_channel_repeat"], "Y")
        self.assertEqual(row["persistence_after_intervention"], "Y")
        self.assertEqual(row["needs_human_review"], "Y")
        self.assertIn("repeated channel failures", row["review_reason"])
        self.assertIn("failure persisted after physical intervention", row["review_reason"])

    def test_bank_20_resolves_to_mcchan7_on_gnr(self):
        from app.decoders.bank_map import bank_component
        b20 = bank_component("20", "Granite Rapids")
        self.assertIsNotNone(b20)
        self.assertEqual(b20["component"], "DDR_MCCHAN7")
        self.assertEqual(bank_component("13", "Granite Rapids")["component"], "DDR_MCCHAN0")
        self.assertEqual(bank_component("19", "Granite Rapids")["component"], "DDR_MCCHAN6")
        self.assertEqual(bank_component("21", "Granite Rapids")["component"], "DDR_MCCHAN8")
        self.assertIsNone(bank_component("25", "Granite Rapids"))

    def test_node_hang_ierr_yields_deviation_never_matches_expected(self):
        target = {
            "title": "Node hang with MCHN7:UNCORR during ras-unified",
            "full_text": "CPU Error Occurred: IERR on CPU 1\nNodeManager reports disappearance of CpuUtilization\nShutdown_Error: MCE when MCIP bit is set",
        }
        inj = {
            "injection_detected": True,
            "injected_error_type": "memory-uncorrectable-non-fatal",
        }
        corr = correlate_injection(inj, target=target)
        self.assertEqual(corr["behavior_verdict"], "DEVIATION")
        self.assertNotEqual(corr["behavior_verdict"], "MATCHES_EXPECTED")
        self.assertIn("DEVIATION from expected RAS behavior", corr["behavior_note"])

    def test_cross_run_address_comparison_undetermined_not_spontaneous(self):
        inj = {
            "injection_detected": True,
            "injected_phys_addr": "0x30570c98780",
            "injected_error_type": "memory-uncorrectable-non-fatal",
        }
        decoded = {
            "evidence": {
                "mc_status": {"bank": "20", "bank_unit": "DDR_MCCHAN7"},
                "mc_addr": "0x000003ea1237d8c0",
            }
        }
        cross_run = {
            "instances_extracted": [
                {"bank": "20", "mc_addr": "0x00000300acf338c0"},
                {"bank": "20", "mc_addr": "0x000004007f8ae2c0"},
            ],
            "cross_run_channel_repeat": True,
        }
        corr = correlate_injection(inj, decoded=decoded, cross_run=cross_run)
        self.assertEqual(corr["correlation_status"], "INJECTION_CORRELATION_UNDETERMINED")
        self.assertIn("injected address and failing address are from different runs; per-run pairing required", corr["correlation_explanation"])
        self.assertNotEqual(corr["correlation_status"], "SPONTANEOUS_ERROR_SEPARATE_FROM_INJECTION")


if __name__ == "__main__":
    unittest.main()
