"""Executable inventory; registration is not proof of execution readiness."""
from pathlib import Path
import json
ROOT=Path(__file__).parent

def catalog():
    research=json.loads((ROOT/"research_registry.json").read_text())
    notes=json.loads((ROOT/"btc_notes_registry.json").read_text())
    rows=[]
    for group,items in list(research.items())+list(notes.items()):
        if not isinstance(items,list): continue
        for item in items:
            if not isinstance(item,dict) or "id" not in item: continue
            s=item["id"]
            if s in {"ALT04","ALT17","ALT18","ALT19","ALT20"}: state="context_required"
            elif s=="ALT16": state="paired_engine_required"
            elif s.startswith(("COM","HC","SMC")): state="upstream_required"
            elif s in {"TECH_WAVE_PROXY","TECH_PITCHFORK","TECH_GANN_GRID"}: state="experimental"
            else: state="standalone"
            rows.append(dict(id=s,name=item.get("name",s),group=group,readiness=state,duplicate_of="PA01:Breakout" if s=="ALT10" else None))
    return rows

def selectable(experimental=False):
    return [r["id"] for r in catalog() if r["readiness"]=="standalone" or (experimental and r["readiness"]=="experimental")]
