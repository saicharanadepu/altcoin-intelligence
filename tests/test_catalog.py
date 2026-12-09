from altcoin.catalog import catalog,selectable

def test_catalog():
    rows=catalog()
    assert len(rows)==115
    assert len({r["id"] for r in rows})==115
    assert len(selectable())==53
    assert "ALT04" not in selectable()
    assert "PA12:Retest" in selectable()
    assert "TECH_WAVE_PROXY" in selectable(True)
    assert "TECH_WAVE_PROXY" not in selectable()
