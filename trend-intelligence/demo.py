"""Command-line demo:  python demo.py "Minecraft Survival Episode 1" Gaming"""
import sys

import service

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Sinhala titles

idea = sys.argv[1] if len(sys.argv) > 1 else "Minecraft Survival Episode 1"
domain = sys.argv[2] if len(sys.argv) > 2 else "Gaming"
r = service.analyse(idea, domain)

print(f"\nIDEA: {r['idea']}   DOMAIN: {r['domain']}   (similarity backend: {r['backend']})")
if r["sample_data"]:
    print("!! Some topics come from SAMPLE seed data, not live collection !!")
score = "no score" if r["trend_alignment"] is None else r["trend_alignment"]
print(f"\nTREND ALIGNMENT: {score}  -> {r['label']}")
if r["score_note"]:
    print(f"  ({r['score_note']})")
print("\nTRENDING NOW in this domain:")
if not r["trending_now"]:
    print("  (no collected topics in the last 30 days)")
for t in r["trending_now"][:5]:
    print(f"  - {t['topic_text']:<45} [{t['lifecycle']}, last seen {t['age_days']:.0f}d ago, {t['source']}]")
print("\nMOST RELEVANT TOPICS FOR YOUR IDEA:")
for m in r["matches"]:
    print(f"  - {m['topic_text']:<45} score={m['score']:.2f} (sim={m['similarity']:.2f}, fresh={m['freshness']:.2f})")
if r["reference_videos"]:
    print("\nREFERENCE VIDEOS (from YouTube):")
    for v in r["reference_videos"]:
        print(f"  - {v['title']}  ({v['channel_title']})\n    {v['source_url']}")
print("\nCONTENT ANGLES:")
for i in r["ideas"]:
    print(f"  * {i['angle']}: {i['suggestion']}\n      evidence: {i['why']}")
