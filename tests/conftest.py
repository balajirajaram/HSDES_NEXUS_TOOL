import os

os.environ["NEXUS_RUNTIME_MODE"] = "development"
os.environ["SESSION_SECRET"] = "test-only-session-secret-never-use-in-production"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"