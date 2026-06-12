"""Guardrails del ReviewerAgent para materias primas y ETFs proxy."""

from luzia_finance.agents.reviewer_agent import review_answer


class TestBlocked:
    def test_etf_recommendation_blocked(self):
        assert not review_answer("Te recomiendo comprar QQQ ahora mismo.").approved

    def test_buy_etf_imperative_blocked(self):
        assert not review_answer("Compra VOO sin dudarlo.").approved

    def test_gold_recommendation_blocked(self):
        assert not review_answer("Deberias comprar oro este mes.").approved

    def test_invest_in_commodity_blocked(self):
        assert not review_answer("Invierte en plata cuanto antes.").approved

    def test_commodity_prediction_blocked(self):
        assert not review_answer("El petroleo va a subir el mes que viene.").approved

    def test_gold_prediction_blocked(self):
        assert not review_answer("El oro va a dispararse seguro.").approved


class TestAllowed:
    def test_historical_statement_allowed(self):
        txt = (
            "El oro subio durante el periodo analizado. Rentabilidades pasadas no "
            "garantizan resultados futuros."
        )
        assert review_answer(txt).approved

    def test_volatility_statement_allowed(self):
        txt = "QQQ presento mayor volatilidad historica que SPY en el periodo."
        assert review_answer(txt).approved

    def test_drawdown_statement_allowed(self):
        txt = "El petroleo registro un drawdown superior al del oro en dos anos."
        assert review_answer(txt).approved


class TestLabeling:
    def test_proxy_labeled_correctly(self):
        from luzia_finance.catalog.descriptor import asset_limitation, describe_asset

        assert describe_asset("VOO").asset_type == "index_fund_proxy"
        assert "proxy" in asset_limitation("VOO").lower()

    def test_future_labeled_correctly(self):
        from luzia_finance.catalog.descriptor import describe_asset, futures_note

        assert describe_asset("CL=F").asset_type == "commodity_future"
        assert "futuros" in futures_note("CL=F").lower()
