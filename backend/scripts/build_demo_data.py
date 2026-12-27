"""Build the demo seed from the pilot pack in data/. Phone numbers are cut to the last four digits."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT.parent / "data"


def rows(name):
    return [json.loads(x) for x in (DATA / name).read_text(encoding="utf-8").splitlines() if x.strip()]


events = rows("ndr_events.jsonl")[:150]
for e in events:
    e["customer"]["name"] = e["customer"]["name"].split()[0]
    e["address"]["line1"] = "Address hidden in demo"
    e["customer"]["phone"] = "******" + e["customer"]["phone"][-4:]
conversations = rows("sample_conversations.jsonl")[:60]
out = ROOT / "app" / "data" / "demo_seed.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"events": events, "conversations": conversations}, ensure_ascii=False), encoding="utf-8")
print(f"{len(events)} events, {len(conversations)} conversations -> {out}")
