"""Error injection detection, RAS recovery evaluation, and cross-run correlation.

Identifies deliberate hardware error injection (APEI EINJ, fisher, ras-unified/
ras-hard/ras-base test suites) from attached logs and ticket context, extracts
injection targets and parameters, evaluates expected vs observed RAS recovery,
correlates injected addresses with decoded failure evidence, and computes
cross-run correlation findings (repeated channel failures across distinct addresses,
identical first-error source across runs, multi-bank propagation, and persistence
after physical intervention).
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_REGISTRY_PATH = Path(__file__).resolve().parent / "knowledge" / "injection_frameworks.json"
_REGISTRY_CACHE: Optional[Dict[str, Any]] = None


def load_injection_registry() -> Dict[str, Any]:
    """Load the extensible JSON registry of injection frameworks and rules."""
    global _REGISTRY_CACHE
    if _REGISTRY_CACHE is not None:
        return _REGISTRY_CACHE
    try:
        if _REGISTRY_PATH.exists():
            _REGISTRY_CACHE = json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))
        else:
            _REGISTRY_CACHE = {}
    except Exception:
        _REGISTRY_CACHE = {}
    return _REGISTRY_CACHE or {}


def detect_injection(text: str, target: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Detect error injection frameworks and extract structured injection records."""
    reg = load_injection_registry()
    combined_text = str(text or "")
    if target:
        target_text = " ".join(filter(None, [
            str(target.get("title") or ""),
            str(target.get("description") or ""),
            str(target.get("full_text") or ""),
            str(target.get("tag") or ""),
        ]))
        combined_text = f"{target_text}\n{combined_text}"

    if not combined_text.strip():
        return {"injection_detected": False}

    has_einj = bool(re.search(
        r"(?i)(?:APEI\s+EINJ\s+is\s+enabled|APEI\s+EINJ\s+module\s+load|"
        r"inject:\s*detected\s+.*family\s+\d+\s+model\s+\d+|"
        r"quirks:\s*hardening\s+operating\s+system\s+settings|\beinj\b)",
        combined_text
    ))

    has_fisher = bool(re.search(
        r"(?i)(?:fisher:\s*error\s+injection\s+workload\s+exerciser|"
        r"fisher:\s*version:|fish:\s*version:|['\"]?fisher_version['\"]?\s*:|\bfisher\b)",
        combined_text
    ))

    test_suite = ""
    for suite in (reg.get("injecting_test_suites") or ["ras-unified", "ras-hard", "ras-base"]):
        if re.search(rf"(?i)\b{re.escape(suite)}\b", combined_text):
            test_suite = suite
            break

    subtest_keyword = ""
    for kw in (reg.get("injecting_subtest_keywords") or ["-poison", "-correctable", "-uncorrectable", "patrol-scrub", "partial-writes"]):
        if re.search(rf"(?i){re.escape(kw)}", combined_text):
            subtest_keyword = kw
            break

    # Look for metadata dict
    meta_dict: Dict[str, Any] = {}
    meta_match = re.search(r"(?i)#\s*metadata:\s*(\{.*?\})", combined_text)
    if meta_match:
        raw_meta = meta_match.group(1).strip()
        try:
            meta_dict = ast.literal_eval(raw_meta)
        except Exception:
            try:
                meta_dict = json.loads(raw_meta)
            except Exception:
                for kv in re.finditer(r"['\"]?(\w+)['\"]?\s*:\s*['\"]?([^'\",}]+)['\"]?", raw_meta):
                    meta_dict[kv.group(1)] = kv.group(2).strip()

    fisher_version = str(meta_dict.get("fisher_version") or "").strip()
    if not fisher_version:
        fv_m = re.search(r"(?i)(?:fisher|fish):\s*version:\s*([^\s,;]+)", combined_text)
        if fv_m:
            fisher_version = fv_m.group(1).strip()

    error_type = str(meta_dict.get("error_type") or "").strip()
    if not error_type:
        et_m = re.search(r"(?i)(?:error_type|injected_error_type|error-type)\s*[:=]\s*['\"]?([a-zA-Z0-9_-]+)", combined_text)
        if et_m:
            error_type = et_m.group(1).strip()
        elif "uncorrectable-non-fatal" in combined_text.lower():
            error_type = "memory-uncorrectable-non-fatal"
        elif "uncorrectable-fatal" in combined_text.lower():
            error_type = "memory-uncorrectable-fatal"
        elif "correctable" in combined_text.lower() and (has_fisher or has_einj):
            error_type = "memory-correctable"

    phys_addr = str(meta_dict.get("phys_addr") or "").strip()
    if not phys_addr:
        pa_m = re.search(r"(?i)(?:phys_addr|physical_address|target_addr)\s*[:=]\s*['\"]?(0x[0-9a-fA-F]+)", combined_text)
        if pa_m:
            phys_addr = pa_m.group(1).strip()

    virt_addr = str(meta_dict.get("virt_addr") or "").strip()
    if not virt_addr:
        va_m = re.search(r"(?i)(?:virt_addr|virtual_address)\s*[:=]\s*['\"]?(0x[0-9a-fA-F]+)", combined_text)
        if va_m:
            virt_addr = va_m.group(1).strip()

    instruction = str(meta_dict.get("instruction") or "").strip()
    if not instruction:
        inst_m = re.search(r"(?i)(?:consuming\s+instruction|instruction)\s*[:=]\s*['\"]?([^\n'\"}]+)", combined_text)
        if inst_m:
            instruction = inst_m.group(1).strip()

    operand_size = str(meta_dict.get("size") or meta_dict.get("operand_size") or "").strip()
    if not operand_size and "DWORD BCST" in combined_text:
        operand_size = "DWORD BCST"

    ip_ptr = str(meta_dict.get("ip") or meta_dict.get("instruction_pointer") or "").strip()
    if not ip_ptr:
        ip_m = re.search(r"(?i)\b(?:RIP|instruction\s+pointer|'ip'):\s*['\"]?(0x[0-9a-fA-F]+)", combined_text)
        if ip_m:
            ip_ptr = ip_m.group(1).strip()

    prng_seed = ""
    seed_m = re.search(r"(?i)PRNG\s+seed\s*[:=]\s*(0x[0-9a-fA-F]+|\w+)", combined_text)
    if seed_m:
        prng_seed = seed_m.group(1).strip()

    subtest_progress = ""
    prog_m = re.search(r"(?i)#\s*(\d+)\s*/\s*(\d+)\s*=\s*(\d+%)", combined_text)
    if prog_m:
        subtest_progress = f"{prog_m.group(1)} of {prog_m.group(2)} ({prog_m.group(3)})"
    else:
        prog_m2 = re.search(r"(?i)#\s*(\d+)\s+of\s+(\d+)\s*\(([^)]+)\)", combined_text)
        if prog_m2:
            subtest_progress = f"{prog_m2.group(1)} of {prog_m2.group(2)} ({prog_m2.group(3)})"

    detected = bool(has_einj or has_fisher or meta_dict or (test_suite and subtest_keyword) or phys_addr or error_type)

    framework_name = ""
    if has_fisher and has_einj:
        ver_str = f" {fisher_version}" if fisher_version else ""
        framework_name = f"fisher{ver_str} via APEI EINJ"
    elif has_fisher:
        ver_str = f" {fisher_version}" if fisher_version else ""
        framework_name = f"fisher{ver_str}"
    elif has_einj:
        framework_name = "APEI EINJ"
    elif test_suite:
        framework_name = f"{test_suite} (error injection test suite)"
    elif detected:
        framework_name = "Hardware error injection"

    return {
        "injection_detected": detected,
        "injection_framework": framework_name,
        "injected_error_type": error_type,
        "injected_phys_addr": phys_addr,
        "injected_virt_addr": virt_addr,
        "consuming_instruction": instruction,
        "operand_size": operand_size,
        "instruction_pointer": ip_ptr,
        "test_suite": test_suite,
        "subtest_progress": subtest_progress,
        "prng_seed": prng_seed,
        "metadata_dict": meta_dict,
    }


def _norm_hex(addr: Any) -> Optional[int]:
    if isinstance(addr, int):
        return addr
    s = str(addr or "").strip()
    if not s:
        return None
    m = re.search(r"0x[0-9a-fA-F]+", s)
    if m:
        try:
            return int(m.group(0), 16)
        except ValueError:
            return None
    try:
        return int(s, 16)
    except ValueError:
        return None


def correlate_injection(injection_record: Dict[str, Any],
                        decoded: Optional[Dict[str, Any]] = None,
                        log_text: str = "",
                        target: Optional[Dict[str, Any]] = None,
                        cross_run: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Correlate injection targets with decoded evidence and evaluate RAS recovery behavior."""
    if not injection_record or not injection_record.get("injection_detected"):
        return {
            "injection_detected": False,
            "correlation_status": "",
            "correlation_explanation": "",
            "resolving_command": "",
            "expected_behavior": "",
            "observed_behavior": "",
            "behavior_verdict": "",
            "behavior_note": "",
            "narrative_reframing": "",
        }

    phys_addr_str = injection_record.get("injected_phys_addr") or ""
    error_type = injection_record.get("injected_error_type") or ""
    framework = injection_record.get("injection_framework") or "error injection"
    instruction = injection_record.get("consuming_instruction") or "consuming instruction"
    ev = (decoded or {}).get("evidence") or {}
    mcs = ev.get("mc_status") or {}
    boot = (decoded or {}).get("boot_flow") or {}
    mc_addr_str = ev.get("mc_addr") or mcs.get("mc_addr") or ""

    reg = load_injection_registry()
    expected_rule = (reg.get("expected_behaviors") or {}).get(error_type) or {}
    expected_text = expected_rule.get("expected") or ""
    if not expected_text and "uncorrectable-non-fatal" in error_type.lower():
        expected_text = "consuming process receives SIGBUS and is killed; system REMAINS ALIVE; error logged as UCNA/SRAR"

    # Evaluate observed behavior across all log and ticket sources
    comments_blob = ""
    if target:
        for c in (target.get("comments_structured") or target.get("comments") or []):
            if isinstance(c, dict):
                comments_blob += "\n" + str(c.get("text") or c.get("description") or "")
            else:
                comments_blob += "\n" + str(c)
    combined_context = "\n".join(filter(None, [
        str(log_text or ""),
        str((target or {}).get("title") or ""),
        str((target or {}).get("description") or ""),
        str((target or {}).get("full_text") or ""),
        str((target or {}).get("status") or ""),
        comments_blob,
    ]))

    hung_or_panicked = (
        bool(re.search(
            r"(?i)(?:\bnode\s+hang\b|\bsystem\s+hang\b|\bhard\s+hang\b|\bsoft\s+hang\b|"
            r"\bsoft\s+lockup\b|\bhung\s+task\b|\bhang\b|\bhung\b|\bnotready\b|\bnot_ready\b|"
            r"ierr\s+on\s+cpu|nodemanager\s+reports\s+disappearance|"
            r"shutdown_error|mce\s+when\s+mcip\s+bit\s+is\s+set|"
            r"kernel\s+panic|not\s+syncing|call\s+trace|\boops\b|\bbug:\s*|"
            r"fatal\s+machine\s+check|machine\s+check\s+exception)",
            combined_context
        ))
        or bool(boot.get("failing_stage"))
    )

    if hung_or_panicked and ("uncorrectable-non-fatal" in error_type.lower() or "ucna" in error_type.lower()):
        observed_text = "Node hang / kernel panic / IERR shutdown observed (system did not remain alive)"
        behavior_verdict = "DEVIATION"
        behavior_note = "This is a DEVIATION from expected RAS behavior. Consuming process should receive SIGBUS and system remain alive; instead system hung/crashed. This may be a SEPARATE defect from any underlying hardware fault -- both can be true simultaneously."
    elif hung_or_panicked and "correctable" in error_type.lower():
        observed_text = "System hung / crash observed on correctable error"
        behavior_verdict = "DEVIATION"
        behavior_note = "This is a DEVIATION from expected RAS behavior (correctable error escalated to crash)."
    else:
        observed_text = "System executed workload / recovery path"
        behavior_verdict = "MATCHES_EXPECTED" if expected_text else "UNDETERMINED"
        behavior_note = "Observed behavior matches expected RAS handling."

    # Direct address comparison with cross-run awareness
    inj_val = _norm_hex(phys_addr_str)
    mca_val = _norm_hex(mc_addr_str)

    has_cross_runs = False
    if cross_run:
        instances = cross_run.get("instances_extracted") or []
        has_cross_runs = len(instances) > 1 or bool(cross_run.get("cross_run_channel_repeat"))
    if not has_cross_runs:
        has_cross_runs = bool(re.search(r"(?i)\b(?:rerun0\d|crashdumps?\s*\(run\s*\d|rerun\s+attempt\s*:\s*0\d)\b", combined_context))

    if inj_val is not None and mca_val is not None:
        if (inj_val >> 6) == (mca_val >> 6):
            correlation_status = "INJECTED_ERROR_CONSUMED"
            correlation_expl = (
                f"The failing MCA address (`{mc_addr_str}`) matches the injected address (`{phys_addr_str}`). "
                "The error was deliberately injected. The DEFECT is that recovery did not behave as expected "
                "-- not that memory spontaneously failed."
            )
            resolving_cmd = ""
        elif has_cross_runs:
            correlation_status = "INJECTION_CORRELATION_UNDETERMINED"
            correlation_expl = "injected address and failing address are from different runs; per-run pairing required"
            resolving_cmd = f"pair injected phys_addr with MC_ADDR for the specific run using sv.sockets.uncore.mca.address_decode({phys_addr_str})"
        else:
            correlation_status = "SPONTANEOUS_ERROR_SEPARATE_FROM_INJECTION"
            correlation_expl = (
                f"The failing MCA address (`{mc_addr_str}`) does NOT match the injected address (`{phys_addr_str}`). "
                "This error occurred independently of the injection and may indicate a real hardware defect."
            )
            resolving_cmd = f"sv.sockets.uncore.mca.address_decode({mc_addr_str})  # map failing spontaneous physical address to DIMM/channel"
    elif inj_val is not None and mca_val is None:
        correlation_status = "INJECTION_CORRELATION_UNDETERMINED"
        correlation_expl = (
            f"Injection detected with target physical address (`{phys_addr_str}`), but MC_ADDR is missing (ADDRV=0 or not captured). "
            "Cannot determine whether the failing bank is the injection target. Manual decode required."
        )
        _bank = mcs.get("bank", "N")
        resolving_cmd = f"sv.sockets.uncore.mca.address_decode({phys_addr_str}) or rdmsr -a $((0x402+4*{_bank}))  # MC{_bank}_ADDR (OS) to capture MC_ADDR for comparison with injected {phys_addr_str}"
    elif inj_val is None and mca_val is not None:
        correlation_status = "INJECTION_CORRELATION_UNDETERMINED"
        correlation_expl = (
            f"Failing MCA address captured (`{mc_addr_str}`), but injected physical address is missing from the logs. "
            "Cannot determine whether the failing bank is the injection target."
        )
        resolving_cmd = f"sv.sockets.uncore.mca.address_decode({mc_addr_str}) or check injection test log / metadata line for target phys_addr"
    else:
        correlation_status = "INJECTION_CORRELATION_UNDETERMINED"
        correlation_expl = (
            "Injection detected, but addresses could not be compared (missing MC_ADDR, or address not decodable to a channel). "
            "Manual decode required."
        )
        resolving_cmd = f"sv.sockets.uncore.mca.address_decode({phys_addr_str})" if phys_addr_str else "status_scope.run(analyzers=['mca','memory'])"

    target_loc = f"`{phys_addr_str}`" if phys_addr_str else "target memory"
    inst_desc = f"`{instruction}`" if instruction and instruction != "consuming instruction" else "the workload"
    deviation_desc = observed_text.lower()
    reframing = (
        f"Poison was deliberately injected at {target_loc} by {framework} and consumed by {inst_desc}. "
        f"Presence of MCA/poison signatures is EXPECTED. "
        f"The reportable finding is {deviation_desc} ({behavior_verdict} from expected {error_type or 'RAS'} recovery)."
    )

    return {
        "injection_detected": True,
        "correlation_status": correlation_status,
        "correlation_explanation": correlation_expl,
        "resolving_command": resolving_cmd,
        "expected_behavior": expected_text,
        "observed_behavior": observed_text,
        "behavior_verdict": behavior_verdict,
        "behavior_note": behavior_note,
        "narrative_reframing": reframing,
    }


def correlate_cross_run(text: str, target: Optional[Dict[str, Any]] = None,
                        decoded: Optional[Dict[str, Any]] = None,
                        product: str = "") -> Dict[str, Any]:
    """Extract failure instances across runs/comments/dumps and compute cross-run findings."""
    combined = str(text or "")
    if not product and target:
        product = target.get("family") or target.get("platform") or ""
    comments_text = ""
    if target:
        comments_list = target.get("comments_structured") or target.get("comments") or []
        for c in comments_list:
            if isinstance(c, dict):
                comments_text += "\n" + str(c.get("text") or c.get("description") or "")
            else:
                comments_text += "\n" + str(c)
        desc = str(target.get("description") or "")
        ft = str(target.get("full_text") or "")
        combined = f"{desc}\n{comments_text}\n{ft}\n{combined}"

    # Extract all distinct MCA address instances: (bank, addr, socket)
    # Match patterns like MC20_ADDR 0x..., MC_ADDR 0x..., McBank = 20 ... status ...
    instances: List[Dict[str, Any]] = []
    seen_inst = set()

    # Pattern for bank-specific address: MC<N>_ADDR: 0x..., MC ADDR: 0x... or Bank <N> ... 0x...
    for m in re.finditer(r"(?i)\bMC(?:i|(\d+))?[\s_]?ADDR\b\s*[:=]?\s*(0x[0-9A-Fa-f]{3,16})", combined):
        bank = m.group(1) or ""
        addr = m.group(2).strip()
        key = (bank, addr.lower())
        if key not in seen_inst:
            seen_inst.add(key)
            instances.append({"bank": bank, "mc_addr": addr, "socket": ""})

    # Pattern for crashdump / McBank error handler logs: Skt = 0x1, McBank = 20, MC status ..., MC ADDR ...
    for m in re.finditer(
        r"(?i)(?:Skt|Socket)\s*[:=]?\s*(?:0x)?(\d+)[\s\S]{0,400}?McBank\s*[:=]?\s*(\d+)[\s\S]{0,400}?(?:ADDR|Address)\s*[:=]?\s*(0x[0-9A-Fa-f]{3,16})",
        combined
    ):
        skt = m.group(1)
        bank = m.group(2)
        addr = m.group(3).strip()
        key = (bank, addr.lower())
        if key not in seen_inst:
            seen_inst.add(key)
            instances.append({"bank": bank, "mc_addr": addr, "socket": skt})

    # Pattern for first error source across runs: e.g. "0x502c -> cpucore.108" or UBOX table rows
    first_error_sources: List[Dict[str, Any]] = []
    for m in re.finditer(r"(?i)\b(0x[0-9a-fA-F]{3,8})\s*(?:->|\(|:)?\s*([a-zA-Z0-9_:.-]*cpucore\.\d+)", combined):
        port_id = m.group(1).strip()
        core = m.group(2).strip()
        first_error_sources.append({"port_id": port_id, "core": core})

    # Also parse UBOX IERR table rows
    for m in re.finditer(
        r"\|\s*(\d+)\s*\|[^|]*ubox[^|]*\|\s*(?:Ierr|MCerr)\s*\|\s*(\w+)\s*\|[^|]*\|[^|]*\|[^|]*\|[^|]*\|\s*([^|]+?)\s*\|\s*(0x[0-9A-Fa-f]+|)\s*\|([^|]*)\|",
        combined, re.I
    ):
        skt = m.group(1)
        unit = m.group(3).strip()
        addr = m.group(4).strip()
        first_error_sources.append({"port_id": addr, "core": unit, "socket": skt})

    # Physical intervention scanning
    intervention_match = re.search(
        r"(?i)\b(reseat(?:ed|ing)?|swap(?:ped|ping)?|replac(?:ed|ing|ement)|reinstall(?:ed|ing)?)\b",
        comments_text or combined
    )
    intervention_keyword = intervention_match.group(1).lower() if intervention_match else ""

    # Group instances by bank/channel
    by_bank: Dict[str, List[str]] = {}
    for inst in instances:
        b = inst.get("bank") or "20"
        if inst.get("mc_addr"):
            by_bank.setdefault(b, []).append(inst["mc_addr"])

    # Fallback to decoded evidence if only 1 instance found in text
    ev = (decoded or {}).get("evidence") or {}
    mcs = ev.get("mc_status") or {}
    primary_bank = str(mcs.get("bank") or "")

    same_channel_repeat = False
    repeat_channel_desc = ""
    for bank_num, addrs in by_bank.items():
        unique_norm = {_norm_hex(a) for a in addrs if _norm_hex(a) is not None}
        if len(unique_norm) >= 2:
            same_channel_repeat = True
            # Resolve bank channel name
            try:
                from .decoders.bank_map import bank_component
                b_info = bank_component(bank_num, product)
                ch_name = b_info.get("component") if b_info else f"bank {bank_num}"
            except Exception:
                ch_name = f"bank {bank_num}"
            addr_list = ", ".join(addrs[:4])
            repeat_channel_desc = (
                f"Channel {ch_name} (bank {bank_num}) failed in {len(unique_norm)} separate runs "
                f"at DIFFERENT physical addresses ({addr_list}). Repeated failure of one channel across distinct "
                "addresses is a STRONG indicator of a real channel/DIMM/IMC defect rather than an injection artifact."
            )
            break

    # Same first-error source across runs
    same_first_error = False
    first_error_desc = ""
    if len(first_error_sources) >= 2:
        ports = [fe["port_id"].lower() for fe in first_error_sources if fe.get("port_id")]
        cores = [fe["core"].lower() for fe in first_error_sources if fe.get("core")]
        if (len(ports) >= 2 and len(set(ports)) == 1) or (len(cores) >= 2 and len(set(cores)) == 1):
            same_first_error = True
            port_label = first_error_sources[0].get("port_id") or ""
            core_label = first_error_sources[0].get("core") or ""
            first_error_desc = (
                f"First-error source {port_label} ({core_label}) was identical across {len(first_error_sources)} runs. "
                "A consistent core-to-channel relationship supports a physical rather than random cause."
            )

    # Multi-bank same channel propagation
    multi_bank_desc = ""
    banks_present = set(ev.get("mca_banks") or [])
    if {"0", "1", "2", "3"}.intersection(banks_present) and any(int(b) >= 13 for b in banks_present if b.isdigit()):
        core_b = sorted({"0", "1", "2", "3"}.intersection(banks_present))[0]
        uncore_b = sorted(b for b in banks_present if b.isdigit() and int(b) >= 13)[0]
        multi_bank_desc = (
            f"Multiple banks ({', '.join(sorted(banks_present))}) implicate the same memory path: "
            f"Bank {core_b} consumed poison originating from Bank {uncore_b} uncorrectable error. "
            "This represents single-event propagation across the memory-to-core hierarchy."
        )

    # Persistence after intervention
    persistence_after_intervention = False
    persistence_desc = ""
    if intervention_keyword and (same_channel_repeat or len(instances) >= 1 or mcs.get("status") or re.search(r"(?i)\b(?:bank|mc)\s*(\d+)", combined)):
        persistence_after_intervention = True
        ch_label = mcs.get("bank_unit") or "failing"
        persistence_desc = (
            f"Failure recurred on the same channel ({ch_label}) AFTER physical intervention ({intervention_keyword}). "
            "This reduces the likelihood of a contact/seating issue and increases likelihood of a component or controller defect."
        )

    findings: List[str] = []
    if repeat_channel_desc:
        findings.append(f"- **SAME_CHANNEL_DIFFERENT_ADDRESSES:** {repeat_channel_desc}")
    if first_error_desc:
        findings.append(f"- **SAME_FIRST_ERROR_SOURCE_ACROSS_RUNS:** {first_error_desc}")
    if multi_bank_desc:
        findings.append(f"- **MULTI_BANK_SAME_CHANNEL:** {multi_bank_desc}")
    if persistence_desc:
        findings.append(f"- **PERSISTENCE_AFTER_INTERVENTION:** {persistence_desc}")

    return {
        "cross_run_channel_repeat": same_channel_repeat,
        "same_first_error_source": same_first_error,
        "persistence_after_intervention": persistence_after_intervention,
        "intervention_keyword": intervention_keyword,
        "repeat_channel_desc": repeat_channel_desc,
        "first_error_desc": first_error_desc,
        "multi_bank_desc": multi_bank_desc,
        "persistence_desc": persistence_desc,
        "findings": findings,
        "instances_extracted": instances,
    }


def render_injection_section(injection: Dict[str, Any],
                             correlation: Dict[str, Any],
                             cross_run: Optional[Dict[str, Any]] = None) -> str:
    """Render the markdown report section for error injection, RAS recovery, and cross-run correlation."""
    if not injection or not injection.get("injection_detected"):
        return ""

    L = ["## Error Injection & RAS Recovery Analysis"]
    if injection.get("injection_framework"):
        L.append(f"- **Injection Framework:** {injection['injection_framework']}")
    if injection.get("injected_error_type"):
        L.append(f"- **Injected Error Type:** {injection['injected_error_type']}")
    if injection.get("injected_phys_addr"):
        L.append(f"- **Target Physical Address:** `{injection['injected_phys_addr']}`")
    if injection.get("injected_virt_addr"):
        L.append(f"- **Target Virtual Address:** `{injection['injected_virt_addr']}`")
    if injection.get("consuming_instruction"):
        inst = injection["consuming_instruction"]
        sz = f" (operand size: {injection['operand_size']})" if injection.get("operand_size") else ""
        ip = f" @ `{injection['instruction_pointer']}`" if injection.get("instruction_pointer") else ""
        L.append(f"- **Consuming Instruction:** `{inst}`{sz}{ip}")
    if injection.get("test_suite") or injection.get("subtest_progress"):
        suite = injection.get("test_suite") or "injecting test suite"
        prog = f" — {injection['subtest_progress']}" if injection.get("subtest_progress") else ""
        seed = f" (PRNG seed: `{injection['prng_seed']}`)" if injection.get("prng_seed") else ""
        L.append(f"- **Test Suite & Progress:** {suite}{prog}{seed}")

    status = correlation.get("correlation_status")
    expl = correlation.get("correlation_explanation")
    if status:
        L.append(f"- **Injection Correlation:** **{status}** — {expl}")
        if correlation.get("resolving_command") and status == "INJECTION_CORRELATION_UNDETERMINED":
            L.append(f"  - *To resolve:* `{correlation['resolving_command']}`")

    exp = correlation.get("expected_behavior")
    obs = correlation.get("observed_behavior")
    v = correlation.get("behavior_verdict")
    note = correlation.get("behavior_note")
    if exp or obs:
        L.append("- **RAS Expected vs Observed:**")
        if exp:
            L.append(f"  - **Expected:** {exp}")
        if obs:
            L.append(f"  - **Observed:** {obs}")
        if v:
            icon = "⚠️" if v == "DEVIATION" else "✅"
            L.append(f"  - **Verdict:** {icon} **{v}** — {note}")

    if cross_run and cross_run.get("findings"):
        L.append("")
        L.append("### Cross-Run Failure Correlation")
        for f in cross_run["findings"]:
            L.append(f)

    return "\n".join(L)

