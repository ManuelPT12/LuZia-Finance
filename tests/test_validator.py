from luzia_finance.core.validator import (
    VALID_PERIODS,
    validate_input,
    validate_period,
    validate_question,
    validate_ticker,
)


class TestValidateTicker:
    def test_valid(self):
        assert validate_ticker("AAPL").ok
        assert validate_ticker("BRK.B").ok
        assert validate_ticker("IBEX").ok

    def test_empty(self):
        result = validate_ticker("")
        assert not result.ok
        assert result.error

    def test_too_long(self):
        assert not validate_ticker("TOOLONGTICKER").ok

    def test_special_chars(self):
        assert not validate_ticker("AA PL").ok
        assert not validate_ticker("AA@PL").ok
        assert not validate_ticker("AA!PL").ok


class TestValidatePeriod:
    def test_all_valid(self):
        for p in VALID_PERIODS:
            assert validate_period(p).ok

    def test_invalid(self):
        assert not validate_period("abc").ok
        assert not validate_period("").ok
        assert not validate_period("1Y").ok  # case sensitive
        assert not validate_period("10x").ok  # unidad invalida
        assert validate_period("10y").ok  # ahora valido


class TestValidateQuestion:
    def test_valid(self):
        assert validate_question("cuales son los riesgos principales?").ok

    def test_empty(self):
        assert not validate_question("").ok

    def test_whitespace_only(self):
        assert not validate_question("   ").ok


class TestValidateInput:
    def test_all_valid(self):
        result = validate_input("AAPL", "cuales son los riesgos", "1y")
        assert result.ok

    def test_multiple_errors_collected(self):
        result = validate_input("", "cuales son los riesgos", "abc")
        assert not result.ok
        assert len(result.errors) == 2
