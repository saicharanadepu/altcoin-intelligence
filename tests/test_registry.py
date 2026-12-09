from altcoin.legacy.smc_strategy_registry import STRATEGIES, configuration_ids

def test_imported_registry():
    assert len(STRATEGIES) == 28
    assert len(configuration_ids()) == 308
    assert 'SMC01' in configuration_ids()
    assert 'DOW10:RSI-HTF-v1:LIQ' in configuration_ids()
