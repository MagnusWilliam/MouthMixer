"""Build the Find panel's pattern library from the downloads (see app/patterns.py). Usage: python tools/build_patterns.py"""
import sys
import time

from mouthmixer.app import patterns as Pt

if __name__ == "__main__":
    t = time.time()
    Pt.build(progress=lambda m: print(f"[{time.time() - t:6.0f}s] {m}", flush=True), limit_songs=int(sys.argv[1]) if len(sys.argv) > 1 else None)
