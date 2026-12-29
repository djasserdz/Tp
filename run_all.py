import subprocess
import sys

for script in ("classic.py", "default.py", "fuzzy.py", "combined.py"):
    subprocess.run([sys.executable, script], check=True)