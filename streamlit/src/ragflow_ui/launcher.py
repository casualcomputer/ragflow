"""Start the packaged Streamlit app without needing the repository checkout."""
from pathlib import Path
import subprocess
import sys


def main():
    entrypoint = Path(__file__).with_name("entrypoint.py")
    try:
        status = subprocess.call([
            sys.executable, "-m", "streamlit", "run", str(entrypoint), *sys.argv[1:]
        ])
    except KeyboardInterrupt:
        status = 130
    raise SystemExit(status)
