"""Run all collectors once (this is what GitHub Actions calls).
   python collect.py                   -> Google Trends + YouTube + manual CSV
   python collect.py --show-filtered   -> also list every kept and dropped YouTube video, with the reason"""
import sys

import config
from collectors import google_trends, manual_import, youtube

if __name__ == "__main__":
    print(google_trends.run())
    result = youtube.run()
    log = result.pop("filter_log", [])
    print(result)
    if "--show-filtered" in sys.argv:
        print(f"[youtube] kept/dropped list written to {youtube.write_filter_report(log, config.FILTER_REPORT)}")
    manual_import.run_manual()
