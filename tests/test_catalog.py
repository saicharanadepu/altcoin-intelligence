from altcoin.catalog import catalog,selectable

def test_catalog():
    rows=catalog()
    assert len(rows)==423
    assert len({r["id"] for r in rows})==423
    assert len(selectable())==183
    assert "ALT04" not in selectable()
    assert "PA12:Retest" in selectable()
    assert "TECH_WAVE_PROXY" in selectable(True)
    assert "TECH_WAVE_PROXY" not in selectable()

    assert "SMC01:RSI-MOM-v1" in selectable()
    assert "SMC01:RSI-HTF-v1" not in selectable()

    assert len(selectable(historical_context=True))==350
    assert "DOW09" not in selectable(historical_context=True)
    assert "SMC01:RSI-HTF-v1" in selectable(historical_context=True)
