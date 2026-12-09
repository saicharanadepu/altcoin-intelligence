import pytest
from altcoin.combinations import FAMILIES,LEVELS,Evidence,confirm
from altcoin.unlock_strategy import Signal

@pytest.mark.parametrize("family",list(FAMILIES))
@pytest.mark.parametrize("level",list(LEVELS))
@pytest.mark.parametrize("side",["BUY","SHORT"])
def test_confluence(family,level,side):
    anchor,required,extra=FAMILIES[family]
    signal=Signal(side,100,99 if side=="BUY" else 101,102 if side=="BUY" else 98,"fixture")
    anchors={anchor:(signal,10)}
    keys=required+extra[:LEVELS[level]]
    evidence={k:Evidence(side,10) for k in keys}
    config=family+":"+level
    assert confirm(config,anchors,evidence,close_time=10).side==side
    for k in keys:
        assert confirm(config,anchors,{n:v for n,v in evidence.items() if n!=k},close_time=10) is None
        assert confirm(config,anchors,{**evidence,k:Evidence(side,9)},close_time=10) is None
        assert confirm(config,anchors,{**evidence,k:Evidence("SHORT" if side=="BUY" else "BUY",10)},close_time=10) is None
