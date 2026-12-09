"""Run periodically using the host scheduler; no additional resident worker."""
import argparse,json
from pathlib import Path
from .unlock_collector import collect

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",required=True)
    parser.add_argument("--db",default="data/unlock_observations.sqlite")
    args=parser.parse_args()
    feeds=json.loads(Path(args.config).read_text())["feeds"]
    if not isinstance(feeds,list) or not feeds:
        parser.error("Configure at least one normalized HTTPS feed")
    Path(args.db).parent.mkdir(parents=True,exist_ok=True)
    report=collect(feeds,args.db)
    print(json.dumps(report))
    return int(any(row["status"]!="ok" for row in report))

if __name__=="__main__":
    raise SystemExit(main())
