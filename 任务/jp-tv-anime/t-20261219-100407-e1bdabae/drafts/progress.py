"""Read completed native artifacts. Does not launch inference."""
import json
from pathlib import Path
from collections import Counter
from datetime import datetime

def status():
    base=Path(__file__).resolve().parent
    read=lambda p:json.loads(p.read_text(encoding="utf-8-sig"))
    ids=[r["id"] for r in read(base.parent/"inputs/corpus.json")]
    rounds=Counter()
    shots=0
    score_count=0
    for key in ids:
        completed=0
        for r in range(1,11):
            d=base/"evolution"/key/f"round-{r:02d}"
            if not (d/"score.json").is_file():break
            try:
                shots+=sum(len(row["shots"]) for row in read(d/"attribution.json"))
                score_count+=1
            except (ValueError,OSError):
                break
            if r!=10 and not (d/"next_rules.json").is_file():break
            completed=r
        rounds[completed]+=1
    print(datetime.now().isoformat(timespec="seconds"))
    print("initial",len(list((base/"initial").glob("*.json"))),"/68, scores",score_count,
          "/680, completed rounds incl. updates",sum(n*k for k,n in rounds.items()),
          "candidate shots",shots)
    print("episodes by completed rounds",sorted(rounds.items()))
    print("supplementary evidence spans",len(list((base/"supplement").glob("*.json"))))
    for r in ("r05","r10"):
        summary=base.parent/"results"/r/"cluster_summary.json"
        if summary.is_file():
            obj=read(summary)
            print(r,"rules",obj["rule_count"],"packages",obj["cluster_count"],
                  "scenes",len(list((summary.parent/"fishing").glob("SC*/storyboard.csv"))))

if __name__=="__main__":status()
