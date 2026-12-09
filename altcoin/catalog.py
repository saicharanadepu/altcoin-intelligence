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
            elif s.startswith("SMC") and s.endswith(":PA"): state="experimental"
            elif s.split(":")[0] in ("COM07","COM08"): state="unlock_context"
            elif s.split(":")[0] in ("COM05","COM06","COM09","COM10"): state="market_context"
            elif s.startswith(("COM","HC","SMC")): state="upstream_required"
            elif s in {"TECH_WAVE_PROXY","TECH_PITCHFORK","TECH_GANN_GRID"}: state="experimental"
            else: state="standalone"
            rows.append(dict(id=s,name=item.get("name",s),group=group,readiness=state,duplicate_of="PA01:Breakout" if s=="ALT10" else None))
    from .legacy.smc_strategy_registry import configuration_ids,STRATEGIES
    from .legacy_adapter import BASELINES,RSI_STANDALONE,CONTEXT_IDS
    for s in sorted(configuration_ids()):
        rows.append(dict(id=s,name=STRATEGIES[s.split(":")[0]][0],group="legacy",readiness="standalone" if s in BASELINES or s in RSI_STANDALONE else "peer_required" if s.startswith("DOW09") else "historical_context" if s in CONTEXT_IDS else "upstream_required",duplicate_of=None))
    return rows

def selectable(experimental=False,historical_context=False):
    return [r["id"] for r in catalog() if r["readiness"]=="standalone" or (historical_context and r["readiness"]=="historical_context") or (experimental and r["readiness"]=="experimental")]
