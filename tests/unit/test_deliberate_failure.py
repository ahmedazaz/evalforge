def test_deliberate_failure() -> None:
    assert 1 == 2, "Deliberate failure to prove that CI blocks broken code"
