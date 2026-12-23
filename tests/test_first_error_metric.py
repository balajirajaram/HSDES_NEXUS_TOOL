from tools.first_error_metric import summarize


def test_first_error_metric_excludes_diagnosed_owner_and_missing_data():
    rows = [
        {"hsd_id": "a", "expected_first_error": "Core", "first_error_metric_status": "literal_reporting_source", "expected_first_reporting_source": "Core"},
        {"hsd_id": "b", "expected_first_error": "DSA", "first_error_metric_status": "diagnosed_owner_not_literal"},
        {"hsd_id": "c", "expected_first_error": "UPI", "first_error_metric_status": "insufficient_source_data"},
    ]
    result = summarize(rows)
    assert result["literal_reporting_source_eligible"] == 1
    assert result["diagnosed_owner_not_literal"] == 1
    assert result["insufficient_or_ambiguous"] == 1
