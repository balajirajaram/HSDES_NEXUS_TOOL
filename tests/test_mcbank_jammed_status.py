"""BIOS 'McBank = 0xN' jammed against a following status word must not merge digits."""
import unittest

from app.log_triage import _decoders


class TestMcBankJammedStatus(unittest.TestCase):
    def test_jammed_bank_and_status_are_split(self):
        dec = _decoders()["mca"]
        line = "McBank = 0x10xBD80000000100134, class SRAR/DCU"
        self.assertEqual(dec._extract_bank(line), 1)
        self.assertEqual([s.lower() for s in dec._extract_status_values(line)], ["0xbd80000000100134"])

    def test_genuine_two_digit_bank_is_preserved(self):
        dec = _decoders()["mca"]
        self.assertEqual(dec._extract_bank("McBank = 0x10, State = 0x4"), 16)
        self.assertEqual(dec._extract_bank("[Mca]McBankErrorHandler: Skt = 0x1, McBank = 0x1, State = 0x2"), 1)

    def test_valid_hex_decimal_punctuation_and_whitespace_forms(self):
        dec = _decoders()["mca"]
        self.assertEqual(dec._extract_bank("McBank = 0xA, State = 0x4"), 10)      # hex bank
        self.assertEqual(dec._extract_bank("Machine Check Bank 12: Status: 0xBA00000000400405"), 12)  # decimal
        self.assertEqual(dec._extract_bank("McBank = 0x3,"), 3)                   # punctuation
        self.assertEqual(dec._extract_bank("McBank = 0x3 0xBE000000E1C40400"), 3)  # whitespace
        self.assertEqual(dec._extract_bank("MCE 5 Bank 7: ba00000000400405"), 7)

    def test_ambiguous_malformed_token_is_not_silently_resolved(self):
        dec = _decoders()["mca"]
        # 0x1 + 0xBD8... (too short to be a status) or 0x1B + 0xD8...: boundary is ambiguous.
        line = "McBank = 0x10xBD800001, State = 0x4"
        self.assertIsNone(dec._extract_bank(line))
        self.assertEqual(dec._extract_status_values(line), [])
        self.assertEqual(dec.parse_limitations(line), ["AMBIGUOUS_BANK_TOKEN"])
        records = dec.parse_log("Memory Errors & McBank = 0x10xBD800001, class SRAR/DCU")
        self.assertEqual([r["bank"] for r in records if r.get("status")], [])

    def test_explicit_bank_number_outranks_component_word_inference(self):
        dec = _decoders()["mca"]
        # Prose words such as "Root-Cause" / "MLC" must not override an explicit bank token.
        self.assertEqual(dec._extract_bank(
            "Root-Cause: Socket: 1, Machine Check Bank 5: Status: 0xEA00000000130E0F"), 5)
        self.assertEqual(dec._extract_bank(
            "Tests completed after reported the BANK5 : Unmerged UPI while MLC stress ran"), 5)
        # Component inference still works for register paths.
        self.assertEqual(dec._extract_bank("socket0.uncore.ncu.mc_status = 0xBA00000000400405"), 5)
        # Prose-only component words without a register path must not invent a bank.
        self.assertIsNone(dec._extract_bank("Root-Cause: design logic stops HW update"))
        # A PythonSV register name carries the bank explicitly and outranks any other
        # component path mentioned on the same flattened line.
        self.assertEqual(dec._extract_bank(
            "DTLB parity ... socket1.cpu.core22.dtlb_cr_mc2_status = 0xF200000000030151 "
            "after the IFU w/a (sv.sockets.cpu.cores.ifu_cr_debug_mode=1)"), 2)

    def test_multiple_banks_in_one_fixture_keep_their_own_statuses(self):
        dec = _decoders()["mca"]
        text = "\n".join([
            "[Mca]McBankErrorHandler: Skt = 0x0, McBank = 0x3, State = 0x4",
            "[CpuRas]MC status 0xBE000000E1C40400, class FATAL",
            "mce: [Hardware Error]: CPU 56: Machine Check Exception: 5 Bank 8: ba00000000400405",
            "McBank = 0x10xBD80000000100134, class SRAR/DCU",
        ])
        pairs = {(r["bank"], str(r["status"]).lower()) for r in dec.parse_log(text) if r.get("status")}
        self.assertEqual(pairs, {
            (3, "0xbe000000e1c40400"), (8, "0xba00000000400405"), (1, "0xbd80000000100134")})

    def test_parse_log_pairs_jammed_status_with_bank_one(self):
        dec = _decoders()["mca"]
        records = dec.parse_log("Memory Errors & McBank = 0x10xBD80000000100134, class SRAR/DCU during test")
        self.assertTrue(records)
        self.assertEqual({r["bank"] for r in records if r.get("status")}, {1})

    def test_benchmark_fixture_synthesizer_does_not_merge_jammed_token(self):
        from tools.rca_benchmark import _BANK_TOKEN_PATTERN, _bank_id_from_token
        tokens = _BANK_TOKEN_PATTERN.findall("McBank = 0x10xBD80000000100134, class SRAR/DCU")
        self.assertEqual([_bank_id_from_token(t) for t in tokens], ["1"])
        tokens = _BANK_TOKEN_PATTERN.findall("McBank = 0x10, State = 0x4")
        self.assertEqual([_bank_id_from_token(t) for t in tokens], ["16"])

    def test_benchmark_nearby_bank_token_sees_jammed_status(self):
        from tools.rca_benchmark import _nearby_bank_token, _bank_id_from_token
        raw = 'LOG_MCDDC_DP_REG" & McBank = 0x10xBD80000000100134, class SRAR/DCU during test'
        token = _nearby_bank_token(raw, "0xBD80000000100134")
        self.assertEqual(_bank_id_from_token(token), "1")


if __name__ == "__main__":
    unittest.main()
