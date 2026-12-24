
import sys
import os
from pathlib import Path
import unittest
import runpy

# Simulate la-unit environment
ROOT = Path(__file__).resolve().parents[0]
sys.path.insert(0, str(ROOT))

# Set the flags as the test does
from app.config import Config
Config.NEXUS_ENABLE_AUTONOMOUS_ROUTING = True
Config.NEXUS_ENABLE_TARGETED_LOG_SEARCH = True

# Mock the router
from app import intent_router as ir
orig_dispatch = ir._dispatch
ir._dispatch = lambda a, c: (_ for _ in ()).throw(RuntimeError("boom"))

try:
    from tests.test_router_analyze_integration import _run
    result = _run()
    print(f"Result: {result}")
except Exception as e:
    print(f"Caught exception: {e}")
finally:
    ir._dispatch = orig_dispatch
