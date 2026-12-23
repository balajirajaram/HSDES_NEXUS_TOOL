from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "app" / "static" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")


def test_progress_ui_has_stream_elapsed_timeout_and_cancel_controls():
    assert "/api/analyze/stream" in APP_JS
    assert "AbortController" in APP_JS
    assert "Date.now() - analysisStartedAt" in APP_JS
    assert "120000" in APP_JS
    assert "Log Extractor builds the full archive before responding" in APP_JS
    assert "configured 120-second connector timeout" not in APP_JS
    assert "Analysis cancelled." in APP_JS
    assert "cancel-analysis-btn" in INDEX_HTML
    assert "analysis-progress-elapsed" in INDEX_HTML


def test_progress_ui_uses_indeterminate_message_for_log_retrieval():
    assert "retrieving_persisted_logs" in APP_JS
    assert "event.message" in APP_JS
    assert "event.current != null && event.total != null" in APP_JS
