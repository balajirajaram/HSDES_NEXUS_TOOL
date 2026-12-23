r"""GNR coherency-slowness monitor capture for PythonSV.

Run this script inside a connected GNR PythonSV session at each phase:

    exec(open(r"<repo>/scripts/gnr_coherency_monitor_dump.py").read())
    capture("idle")
    capture("mid_stress")
    capture("first_slowdown")
    capture("severe_slowdown")

Each capture writes a timestamped text snapshot under C:\temp\sudhir_monitor and
runs status_scope, which writes its normal archive under C:\temp\status_scope.

Collected evidence:
  * CHA TOR / IRQ / RRQ inserts, occupancy, and latency (status_scope CHA plugin)
  * CHA hang summary and TOR dumps (status_scope CHA plugin)
  * CMS horizontal/vertical/ring credit and occupancy/stall registers when the
    installed GNR namednodes collateral exposes them
  * UPI KTILLL TX credits on every port
  * GNR MCA dump and UPI topology

The script is read-only. Missing optional paths are reported and do not abort the
remaining capture. No PMON registers are programmed manually; status_scope owns
its PMON event setup so event definitions stay aligned with installed collateral.
"""

from __future__ import print_function

import datetime
import contextlib
import os
import re
import sys
import traceback

_OUTPUT_ROOT = r"C:\temp\sudhir_monitor"
_CMS_REGISTER_CUES = re.compile(
    r"(?:ring|ingr|egr|occup|stall|credit|cred|pmon|hor|ver)", re.IGNORECASE)
_CMS_EXCLUDE_CUES = re.compile(r"(?:write|set|clear|reset|inject)", re.IGNORECASE)


class _Recorder(object):
    def __init__(self, path):
        self.path = path
        self._console = sys.stdout
        self._file = open(path, "w")

    def line(self, text=""):
        value = str(text)
        self._console.write(value + "\n")
        self._file.write(value + "\n")
        self._file.flush()

    def write(self, text):
        self._console.write(text)
        self._file.write(text)
        self._file.flush()

    def flush(self):
        self._console.flush()
        self._file.flush()

    def close(self):
        self._file.close()


def _session_object(name):
    """Return a PythonSV interactive-session global (usually sv or cd)."""
    import __main__
    return getattr(__main__, name, None)


def _resolve_attr(root, dotted_path):
    current = root
    for part in dotted_path.split("."):
        current = getattr(current, part)
    return current


def _read_value(obj):
    """Read a namednodes register without writing or changing its state."""
    read_method = getattr(obj, "read", None)
    if callable(read_method):
        return read_method()
    return obj


def _safe_dump(recorder, label, getter):
    recorder.line("\n=== {0} ===".format(label))
    try:
        recorder.line(_read_value(getter()))
        return True
    except Exception as exc:
        recorder.line("UNAVAILABLE: {0}: {1}".format(type(exc).__name__, exc))
        return False


def _socket_names(sv_obj):
    names = []
    sockets = getattr(sv_obj, "sockets", None)
    if sockets is not None:
        try:
            for index, _socket in enumerate(sockets):
                names.append("socket{0}".format(index))
        except Exception:
            pass
    if not names:
        for index in range(8):
            if hasattr(sv_obj, "socket{0}".format(index)):
                names.append("socket{0}".format(index))
    return names


def _cms_object(sv_obj, socket_name):
    """Resolve CMS using known GNR namednodes layouts."""
    socket = getattr(sv_obj, socket_name)
    candidates = (
        "compute0.uncore.scf.scf_cms.scf_cms0",
        "compute0.uncore.scf.scf_cms0",
        "compute0.uncore.scf.cms.scf_cms0",
    )
    errors = []
    for path in candidates:
        try:
            return _resolve_attr(socket, path), path
        except Exception as exc:
            errors.append("{0}: {1}".format(path, exc))
    raise AttributeError("CMS path not found; " + "; ".join(errors))


def _discover_registers(container, cues=_CMS_REGISTER_CUES, limit=300):
    """Return direct, read-capable CMS members relevant to ring flow control.

    Direct-member discovery avoids recursively traversing the full namednodes tree,
    which can be very slow on live hardware. The installed CMS plugin remains the
    authoritative source for any deeper platform-specific PMON hierarchy.
    """
    found = []
    for name in sorted(set(dir(container))):
        if name.startswith("_") or not cues.search(name) or _CMS_EXCLUDE_CUES.search(name):
            continue
        try:
            value = getattr(container, name)
        except Exception:
            continue
        if callable(getattr(value, "read", None)):
            found.append((name, value))
        if len(found) >= limit:
            break
    return found


def _dump_cms(recorder, sv_obj):
    recorder.line("\n=== CMS / RING CREDIT, OCCUPANCY, AND STALL REGISTERS ===")
    for socket_name in _socket_names(sv_obj):
        recorder.line("\n-- {0} --".format(socket_name))
        try:
            cms, resolved_path = _cms_object(sv_obj, socket_name)
            recorder.line("CMS path: {0}.{1}".format(socket_name, resolved_path))
        except Exception as exc:
            recorder.line("CMS UNAVAILABLE: {0}: {1}".format(type(exc).__name__, exc))
            continue

        registers = _discover_registers(cms)
        if not registers:
            recorder.line("No direct matching CMS registers found in installed collateral.")
        for name, register in registers:
            try:
                recorder.line("{0}.{1} = {2}".format(socket_name, name, _read_value(register)))
            except Exception as exc:
                recorder.line("{0}.{1} = READ_ERROR: {2}".format(socket_name, name, exc))

        # Registers already requested in the HSD. Keep explicit reads even if a
        # collateral version does not expose them through dir().
        for suffix in (
            "reg_hor_dst_sbo_cred_agt0_ad_type",
            "reg_hor_dst_sbo_cred_agt0_ak_type",
            "reg_hor_dst_sbo_cred_agt0_bl_type",
        ):
            try:
                register = getattr(cms, suffix)
                recorder.line("{0}.{1} = {2}".format(
                    socket_name, suffix, _read_value(register)))
            except Exception as exc:
                recorder.line("{0}.{1} = UNAVAILABLE: {2}".format(socket_name, suffix, exc))


def _dump_status_scope(recorder):
    recorder.line("\n=== STATUS_SCOPE: CHA TOR / IRQ / RRQ / HANG DATA ===")
    recorder.line("Command: status_scope.run(collectors=['namednodes'], analyzers=['auto'])")
    try:
        from graniterapids.toolext import status_scope
        with contextlib.redirect_stdout(recorder), contextlib.redirect_stderr(recorder):
            result = status_scope.run(collectors=["namednodes"], analyzers=["auto"])
        recorder.line("status_scope result: {0}".format(result))
        recorder.line("Expected archive root: C:\\temp\\status_scope")
        return True
    except Exception as exc:
        recorder.line("STATUS_SCOPE FAILED: {0}: {1}".format(type(exc).__name__, exc))
        recorder.line(traceback.format_exc())
        return False


def capture(label="snapshot", run_status_scope=True):
    """Capture one synchronized coherency-monitor snapshot.

    Call at idle, mid-stress, first slowdown, and severe slowdown/hang. Keep the
    label short and unique so files can be aligned with workload timestamps.
    """
    sv_obj = _session_object("sv")
    cd_obj = _session_object("cd")
    if sv_obj is None:
        raise RuntimeError("PythonSV global 'sv' is unavailable; connect to the target first.")

    safe_label = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(label)).strip("_") or "snapshot"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    if not os.path.isdir(_OUTPUT_ROOT):
        os.makedirs(_OUTPUT_ROOT)
    output_path = os.path.join(_OUTPUT_ROOT, "{0}_{1}.txt".format(stamp, safe_label))
    recorder = _Recorder(output_path)

    try:
        recorder.line("GNR coherency monitor capture")
        recorder.line("Timestamp: {0}".format(datetime.datetime.now().isoformat()))
        recorder.line("Phase: {0}".format(label))
        recorder.line("Read-only capture: yes")

        _safe_dump(
            recorder,
            "UPI TOPOLOGY",
            lambda: _capture_topology(recorder))
        _safe_dump(
            recorder,
            "UPI KTILLL TX CREDITS",
            lambda: sv_obj.sockets.ios.uncore.upi.upis.upi_regs.ktilll_tx_crd_p0)

        if cd_obj is not None and callable(getattr(cd_obj, "mca_dump_gnr", None)):
            recorder.line("\n=== GNR MCA DUMP ===")
            try:
                with contextlib.redirect_stdout(recorder), contextlib.redirect_stderr(recorder):
                    cd_obj.mca_dump_gnr()
                recorder.line("mca_dump_gnr() completed.")
            except Exception as exc:
                recorder.line("MCA DUMP FAILED: {0}: {1}".format(type(exc).__name__, exc))
        else:
            recorder.line("\n=== GNR MCA DUMP ===")
            recorder.line("UNAVAILABLE: PythonSV global 'cd.mca_dump_gnr' not found.")

        _dump_cms(recorder, sv_obj)

        if run_status_scope:
            _dump_status_scope(recorder)
        else:
            recorder.line("\n=== STATUS_SCOPE ===")
            recorder.line("Skipped by caller (run_status_scope=False).")

        recorder.line("\n=== OUTPUT CHECKLIST ===")
        recorder.line("Snapshot: {0}".format(output_path))
        recorder.line("Attach the matching C:\\temp\\status_scope\\status_scope_<timestamp>.zip")
        recorder.line("Compare reg-CHA structure occupancy.log columns: TOR, IRQ, RRQ.")
        recorder.line("Correlate this phase with workload throughput and SSH/latency timestamps.")
    finally:
        recorder.close()

    print("Capture complete: {0}".format(output_path))
    return output_path


def _capture_topology(recorder):
    import graniterapids.upi.upiStatus as upi_status
    with contextlib.redirect_stdout(recorder), contextlib.redirect_stderr(recorder):
        upi_status.printTopology()
    return "Topology capture completed."


if __name__ == "__main__":
    capture("snapshot")
