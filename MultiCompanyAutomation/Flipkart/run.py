import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from automation import connect_gmail, run_company
from run_all import COMPANIES

if __name__ == "__main__":
    config = next(c for c in COMPANIES if c["name"] == "Flipkart")
    gmail = connect_gmail()
    run_company(config, gmail, root=ROOT)
