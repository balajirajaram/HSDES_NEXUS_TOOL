"""One bounded READ-ONLY live HSDES probe: confirm backend-then-cached behavior.
No writes, no SSH, no bulk. Stops on any throttling/error."""
import asyncio

from app.config import Config
from app.hsdes_client import HSDESClient

HSD_ID = "16031734105"


async def main():
    Config.NEXUS_ENABLE_RETRIEVAL_CACHE = True
    c = HSDESClient()
    if not c.enabled:
        print("PROBE_SKIPPED client_disabled")
        return
    r1 = await c.get_article(HSD_ID)
    if isinstance(r1, dict) and r1.get("error"):
        print("PROBE_STOP first_read_error:", str(r1.get("error"))[:80])
        return
    states_after_first = list(c.retrieval_operational_states)
    r2 = await c.get_article(HSD_ID)
    states_after_second = list(c.retrieval_operational_states)
    cached = states_after_second.count("CACHE_HIT") >= 1 or states_after_second.count("REQUEST_DEDUPLICATED") >= 1
    same = (r1.get("id") == r2.get("id"))
    print("backend_calls:", c._rctx.backend_calls)
    print("first_states:", states_after_first[-3:])
    print("second_served_from_cache:", cached, "same_content:", same)
    print("writes_enabled:", Config.HSDES_WRITE_ENABLED)


if __name__ == "__main__":
    try:
        asyncio.run(asyncio.wait_for(main(), timeout=60))
    except Exception as exc:  # throttle/VPN/etc -> stop, do not retry
        print("PROBE_STOP", type(exc).__name__, str(exc)[:80])
