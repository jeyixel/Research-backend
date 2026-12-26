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
if r["trend_reason"]:
    print(f"  {r['trend_reason']}")
if r["score_note"]:
    print(f"  ({r['score_note']})")
print("\nTRENDING NOW in this domain:")
if not r["trending_topics"] and not r["trending_now"]:
    print("  (nothing collected yet, run python collect.py)")
for t in r["trending_topics"][:10]:
    usual = "" if t["performance"] is None else f", {t['performance']:.1f}x usual views"
    print(f"  - {t['topic_text']:<35} [{t['status']}, {t['n_channels']} channels "
          f"(without chart: {', '.join(map(str, [t['n_uploads'], *t['earlier']]))}), {t['views']:,} views{usual}]")
for t in r["trending_now"][:5]:
    print(f"  - {t['topic_text']:<35} [Google searches, last seen {t['age_days']:.0f}d ago]")
if r["topic_matches"]:
    print("\nTRENDING TOPICS YOUR IDEA MATCHES:")
for m in r["topic_matches"]:
    print(f"  - {m['topic_text']:<35} relevance={m['relevance']:.2f} freshness={m['freshness']:.2f} "
          f"trend strength={m['trend_strength']:.2f} [{m['status']}]")
print("\nMOST RELEVANT SINGLE VIDEOS AND SEARCHES:")
for m in r["matches"]:
    print(f"  - {m['topic_text']:<45} score={m['score']:.2f} (sim={m['similarity']:.2f}, fresh={m['freshness']:.2f})")
if r["reference_videos"]:
    print("\nREFERENCE VIDEOS (from YouTube):")
    for v in r["reference_videos"]:
        print(f"  - {v['title']}  ({v['channel_title']})\n    {v['source_url']}")
print("\nCONTENT ANGLES:")
for i in r["ideas"]:
    print(f"  * {i['angle']}: {i['suggestion']}\n      evidence: {i['why']}")
