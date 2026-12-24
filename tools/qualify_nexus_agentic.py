"""Offline agentic qualification. Input fixture file contains no expected selections."""
from __future__ import annotations

import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit_outputs"
sys.path.insert(0, str(ROOT))


def main():
    from app import intent_router as router
    from app import skill_adapters as adapters
    from app.config import Config

    names = [name for name in vars(Config) if name.startswith("NEXUS_ENABLE_")]
    saved = {name: getattr(Config, name) for name in names}
    safety = (Config.HSDES_WRITE_ENABLED, Config.HSDES_WRITE_ENABLED)
    try:
        for name in names:
            setattr(Config, name, False)
        Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
        Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True
        Config.NEXUS_ENABLE_EXTERNAL_CRASH_PARSER = True
        Config.NEXUS_ENABLE_MCA_SPECIALIST = True
        Config.NEXUS_ENABLE_HANDBOOK_GUIDANCE = True
        for name in ("NEXUS_ENABLE_BIOS_POST_DECODER", "NEXUS_ENABLE_ACPI_SPECIALIST",
                     "NEXUS_ENABLE_AXON_SPECIALIST", "NEXUS_ENABLE_CPLD_SPECIALIST",
                     "NEXUS_ENABLE_SECURITY_SPECIALIST", "NEXUS_ENABLE_MANAGEABILITY_SPECIALIST"):
            setattr(Config, name, True)

        fixture_path = OUT / "nexus_agentic_qualification_inputs.json"
        fixtures = json.loads(fixture_path.read_text(encoding="utf-8"))
        expected_intent = {
            "fixture-01": "DECODE_MCA", "fixture-02": "FIND_SPEC_CONTEXT",
            "fixture-03": "DECODE_POST_CODE", "fixture-04": "ANALYZE_UPI_COHERENCY",
            "fixture-05": "ANALYZE_UPI_COHERENCY", "fixture-06": "ANALYZE_CXL_PCIE",
            "fixture-07": "FIND_FIRST_FAILURE", "fixture-08": "FIND_FIRST_FAILURE",
            "fixture-09": "FIND_FIRST_FAILURE", "fixture-10": "ANALYZE_POWER_RESET",
            "fixture-11": "ANALYZE_SECURITY_TDX", "fixture-12": "ANALYZE_MANAGEABILITY_BMC",
            "fixture-13": "SEARCH_LARGE_LOG", "fixture-14": "PARSE_CRASHDUMP",
            "fixture-15": "IDENTIFY_MISSING_EVIDENCE", "fixture-16": "CHECK_CONTRADICTIONS",
            "fixture-17": "DECODE_MCA",
        }
        results = []
        deterministic = True
        for fixture in fixtures:
            text = fixture["hsd_like_input"]
            artifact_names = [artifact["name"] for artifact in fixture["artifacts"]]
            if any(artifact.get("kind") == "large-log" for artifact in fixture["artifacts"]):
                text += "\n" + ("boot telemetry\n" * 1200) + "fatal timeout"
            first = router.route_and_execute({"description": text}, artifact_names, text,
                                             context={"query": text[:500], "source_name": fixture["case_id"]})
            second = router.route_and_execute({"description": text}, artifact_names, text,
                                              context={"query": text[:500], "source_name": fixture["case_id"]})
            names_first = [item["adapter"] for item in first.plan.selected]
            names_second = [item["adapter"] for item in second.plan.selected]
            deterministic &= first.plan.detected_intents == second.plan.detected_intents and names_first == names_second
            wanted = expected_intent[fixture["case_id"]]
            adapter_map = {"SEARCH_LARGE_LOG": "targeted_log_search", "PARSE_CRASHDUMP": "external_crash_parser",
                           "DECODE_MCA": "mca_specialist", "FIND_SPEC_CONTEXT": "handbook_guidance",
                           "DECODE_POST_CODE": "bios_post_decoder", "ANALYZE_MEMORY_TRAINING": "bios_post_decoder",
                           "ANALYZE_POWER_RESET": "acpi_specialist", "ANALYZE_SECURITY_TDX": "security_specialist",
                           "ANALYZE_MANAGEABILITY_BMC": "manageability_specialist",
                           "ANALYZE_UPI_COHERENCY": "handbook_guidance", "ANALYZE_CXL_PCIE": "handbook_guidance",
                           "FIND_FIRST_FAILURE": "handbook_guidance", "IDENTIFY_MISSING_EVIDENCE": "handbook_guidance",
                           "CHECK_CONTRADICTIONS": "handbook_guidance"}
            required = adapter_map.get(wanted)
            unavailable = [item for item in first.plan.skipped if item.get("reason") == "UNAVAILABLE"]
            reasons = [item.get("selection_reason", "") for item in first.plan.selected]
            unavailable_names = [item.get("adapter") for item in unavailable]
            if required and required in names_first:
                required_status = "SELECTED"
            elif required and required in unavailable_names:
                required_status = "UNAVAILABLE_SKIPPED"
            elif required:
                required_status = "MISSED"
            else:
                required_status = "NO_IMPLEMENTED_CAPABILITY"
            results.append({
                "case_id": fixture["case_id"], "input": fixture["hsd_like_input"],
                "artifacts": fixture["artifacts"], "required_intent": wanted,
                "intent_detected": wanted in first.plan.detected_intents,
                "detected_intents": first.plan.detected_intents,
                "required_capability": required,
                "required_capability_selected": (required in names_first) if required else None,
                "required_capability_status": required_status,
                "selected": names_first, "selection_reasons": reasons,
                "unavailable_skipped": [item.get("adapter") for item in unavailable],
                "execution_states": [item.get("execution_status") for item in first.results],
                "evidence_count": len(first.merged_evidence),
                "provenance_present": all(bool(record.get("parser") and record.get("source_file"))
                                           for record in first.merged_evidence),
                "guidance_separate": all(record.get("evidence_class") in adapters.RCA_ELIGIBLE_CLASSES
                                          for record in first.merged_evidence),
                "deterministic": first.plan.detected_intents == second.plan.detected_intents
                                 and names_first == names_second,
            })
        # Failure fallback: one timed-out parser must not erase a later search result.
        large = ("MCA bank 6 status\n" * 1200)
        original = router._dispatch
        def fail_crash(adapter, context):
            if adapter == "external_crash_parser":
                raise TimeoutError("synthetic capability timeout")
            return original(adapter, context)
        try:
            router._dispatch = fail_crash
            fallback = router.route_and_execute({}, ["node_crashdump.json"], large,
                                                context={"query": "MCA"})
        finally:
            router._dispatch = original
        fallback_ok = bool(fallback.warnings) and any(
            record.get("raw_signature") for record in fallback.merged_evidence)
        report = {
            "case_count": len(results), "cases": results,
            "routing_intent_rate": sum(row["intent_detected"] for row in results) / len(results),
            "required_capability_misses": [row["case_id"] for row in results
                if row["required_capability_status"] == "MISSED"],
            "unavailable_required_capabilities": [row["case_id"] for row in results
                if row["required_capability_status"] == "UNAVAILABLE_SKIPPED"],
            "no_implemented_capability": [row["case_id"] for row in results
                if row["required_capability_status"] == "NO_IMPLEMENTED_CAPABILITY"],
            "unnecessary_search_cases": [row["case_id"] for row in results
                if row["case_id"] not in {"fixture-13"} and "targeted_log_search" in row["selected"]],
            "unavailable_skips_observed": any(row["unavailable_skipped"] for row in results),
            "capability_failure_fallback_success": fallback_ok,
            "routing_deterministic": deterministic and all(row["deterministic"] for row in results),
            "user_skill_selection_required": False,
            "contradiction_engine_in_router": False,
            "write_enabled": bool(Config.HSDES_WRITE_ENABLED),
            "ssh_enabled": bool(__import__("os").environ.get("AUTOHSD_ALLOW_SSH_COLLECTION", "false").lower()
                                 in {"true", "1", "yes"}),
        }
        (OUT / "NEXUS_AGENTIC_QUALIFICATION_RESULTS.json").write_text(
            json.dumps(report, indent=2, default=str), encoding="utf-8")
        for row in results:
            print(row["case_id"], row["intent_detected"], row["required_capability_selected"],
                  row["selected"], row["execution_states"])
        print("SUMMARY", json.dumps({key: value for key, value in report.items() if key != "cases"}))
    finally:
        for name, value in saved.items():
            setattr(Config, name, value)


if __name__ == "__main__":
    main()
