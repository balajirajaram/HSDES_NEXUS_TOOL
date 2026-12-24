from app.log_triage import _parse_ierr_table


def test_parse_real_pythonsv_source_name_table():
    text = (
        "|0|0|socket0.uncore.ubox|Ierr |First |0x0 |0x0 |0x0 |Core.CCP.0 |0x0 |\n"
        "|0|0|socket0.uncore.ubox|MCerr |First |0x1 |0x0 |0x81 |DecodingBridge.SCF_CHA.1|0x2ebef20ac78|"
    )
    rows = _parse_ierr_table(text)
    assert rows[0]["source_unit"] == "Core.CCP.0"
    assert rows[0]["priority"] == "First"
    assert rows[1]["source_unit"] == "DecodingBridge.SCF_CHA.1"
