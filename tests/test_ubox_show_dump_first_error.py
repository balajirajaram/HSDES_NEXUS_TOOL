"""UBOX mcerrloggingreg/ierrloggingreg .show() dumps carry the first-error Port ID."""
import unittest

from app.log_triage import _parse_ierr_table

SHOW_DUMP = (
    ">>> sv.sockets.uncore.ubox.ncevents.mcerrloggingreg.show() "
    "0x00000000 : secondmcerrsrcfromcore (27:27) -- Set to '1 if the SecondMCerr... "
    "0x00000000 : secondmcerrsrcvalid (26:26) -- Set to 1 if the SecondMCerrSrcI... "
    "0x00000000 : secondmcerrsrcid (25:16) -- Core.CCP.0 -- Logical Port ID of t... "
    "0x00000000 : firstmcerrsrcfromcore (11:11) -- Set to '1 if the FirstMCErrSr... "
    "0x00000000 : firstmcerrsrcvalid (10:10) -- Set to 1 if the FirstSrcID is va... "
    "0x00000000 : firstmcerrsrcid (09:00) -- Core.CCP.0 -- Logical Port ID of th... "
    "0x00000000 : secondmcerrsrcfromcore (27:27) -- Set to '1 if the SecondMCerr... "
    "0x00000000 : secondmcerrsrcvalid (26:26) -- Set to 1 if the SecondMCerrSrcI... "
    "0x00000000 : secondmcerrsrcid (25:16) -- Core.CCP.0 -- Logical Port ID of t... "
    "0x00000000 : firstmcerrsrcfromcore (11:11) -- Set to '1 if the FirstMCErrSr... "
    "0x00000001 : firstmcerrsrcvalid (10:10) -- Set to 1 if the FirstSrcID is va... "
    "0x000001cd : firstmcerrsrcid (09:00) -- NCEVENTS.SCF_UBOX.0 -- Logical Port... "
    "socket1.uncore.ubox.ncevents.ncevents_cr_ubox_mci_status = 0xb200000080000407"
)


class TestUboxShowDumpFirstError(unittest.TestCase):
    def test_valid_first_mcerr_source_is_extracted_with_port_id(self):
        rows = _parse_ierr_table(SHOW_DUMP)
        first = [r for r in rows if r.get("priority") == "First" and r.get("type") == "MCERR"]
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["source_unit"], "NCEVENTS.SCF_UBOX.0")
        self.assertEqual(first[0]["port_id"], "0x1cd")
        self.assertIn("mcerrloggingreg", first[0]["note"])

    def test_invalid_first_source_is_not_reported(self):
        # The socket-0 block has firstmcerrsrcvalid = 0: Core.CCP.0 is a reset value, not evidence.
        rows = _parse_ierr_table(SHOW_DUMP)
        self.assertFalse(any(r.get("source_unit") == "Core.CCP.0" for r in rows))
        only_invalid = SHOW_DUMP.split("0x00000001 : firstmcerrsrcvalid")[0]
        self.assertEqual(_parse_ierr_table(only_invalid), [])

    def test_ierr_variant(self):
        text = ("sv.socket0.uncore.ubox.ncevents.ierrloggingreg.show() "
                "0x00000001 : firstierrsrcvalid (10:10) -- Set to 1 if ... "
                "0x00000048 : firstierrsrcid (09:00) -- Core.CCP.27 -- Logical Port ID")
        rows = _parse_ierr_table(text)
        self.assertEqual([(r["type"], r["priority"], r["source_unit"], r["port_id"]) for r in rows],
                         [("IERR", "First", "Core.CCP.27", "0x48")])

    def test_conflicting_first_sources_are_ambiguous_not_selected(self):
        from app.analyzer import _ierr_has_source
        text = ("0x00000001 : firstmcerrsrcvalid (10:10) -- valid "
                "0x000001ce : firstmcerrsrcid (09:00) -- GlobalIEH.SCF_UBOX.0 -- Logical Port ID "
                "... later dump ... "
                "0x00000001 : firstmcerrsrcvalid (10:10) -- valid "
                "0x00000088 : firstmcerrsrcid (09:00) -- DecodingBridge.SCF_CHA.8 -- Logical Port ID")
        rows = _parse_ierr_table(text)
        self.assertEqual(len(rows), 1)
        self.assertIn("FIRST_SOURCE_AMBIGUOUS", rows[0]["note"])
        self.assertFalse(_ierr_has_source(rows[0]))


if __name__ == "__main__":
    unittest.main()
