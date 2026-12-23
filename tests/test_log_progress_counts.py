from app.log_analyzer import analyze_log


def test_log_decoder_reports_increasing_real_line_counts():
    events = []
    text = "info line\n" * 20001
    result = analyze_log(text, progress_callback=events.append)
    counts = [event["current"] for event in events]
    assert counts == sorted(counts)
    assert counts[-1] == result["lines_scanned"] == 20001
    assert all(event["total"] == 20001 for event in events)
