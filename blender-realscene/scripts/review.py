"""Compare camera records and preserve the agent's visual observations beside the proofs."""
import argparse
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def difference(a,b):
    if isinstance(a,list) and isinstance(b,list):
        return len(a)!=len(b) or any(difference(x,y) for x,y in zip(a,b))
    if isinstance(a,float) and isinstance(b,float):
        return abs(a-b)>1e-5
    return a!=b


def proof(folder):
    data=load(folder/"proof.json")
    if data["mode"]=="check" or not data["views"]:
        raise ValueError("Expected rendered views, not a camera inventory.")
    for view in data["views"]:
        with (folder/view["file"]).open("rb") as image:
            if image.read(8)!=b"\x89PNG\r\n\x1a\n":
                raise ValueError("Missing PNG proof")
    return data


def compare(base,now):
    changes=[k for k in ("scene","mode","scale","samples","backend","blender")
             if base.get(k)!=now.get(k)]
    if len(base["views"])!=len(now["views"]):
        changes.append("view count")
    for i,(a,b) in enumerate(zip(base["views"],now["views"]),1):
        for k in a.keys()|b.keys():
            if k not in {"error_px","file"} and difference(a.get(k),b.get(k)):
                changes.append(f"{i:02d}.{k}")
    return sorted(changes)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--previous",type=Path)
    parser.add_argument("--decision",choices=["keep","reject","partial"])
    for arg in ["seen","change","result","next","drift"]:
        parser.add_argument("--"+arg)
    args=parser.parse_args()
    root=args.folder
    if not (root/"proof.json").is_file():
        if args.decision or args.previous:
            parser.error("Select a completed proof folder.")
        if not root.is_dir():
            parser.error("Directory does not exist.")
        for f in sorted(root.glob("*/proof.json")):
            review=f.with_name("review.json")
            if review.exists():
                r=load(review)
                print(f.parent.name,r["decision"],r["result"],"→",r["next"])
            else:
                print(f.parent.name,load(f)["mode"],"no review")
        return
    now=proof(root)
    changes=[]
    if args.previous:
        if args.previous.resolve()==root.resolve():
            parser.error("Specify two different runs.")
        changes=compare(proof(args.previous),now)
        print("Capture changes:",changes)
    print("Inspect:",[str(root/v["file"]) for v in now["views"]])
    if not args.decision:
        return
    if not all(s and s.strip() for s in (args.seen,args.change,args.result,args.next)):
        parser.error("Record --seen, --change, --result and --next after inspecting the images.")
    if changes and not (args.drift or "").strip():
        parser.error("Explain intentional capture changes with --drift or repeat with locked settings.")
    entry=dict(decision=args.decision,seen=args.seen,change=args.change,result=args.result,
               next=args.next,previous=str(args.previous.resolve()) if args.previous else None,
               capture_changes=changes,drift=args.drift,blend=now["blend"])
    with (root/"review.json").open("x",encoding="utf-8") as f:
        json.dump(entry,f,ensure_ascii=False,indent=2)


if __name__=="__main__":
    main()
