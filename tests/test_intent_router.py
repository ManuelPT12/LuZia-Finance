"""Tests del router de intenciones."""

from luzia_finance.llm.intent_router import (
    extract_period,
    extract_ticker,
    extract_tickers,
    route_intent,
)
from luzia_finance.core.resolver import resolve_ticker, DataStatus


# ---------------------------------------------------------------------------
# extract_ticker
# ---------------------------------------------------------------------------


class TestExtractTicker:
    def test_explicit_ticker_uppercase(self):
        assert extract_ticker("Analiza TSLA en 1y") == "TSLA"

    def test_company_name_tesla(self):
        assert extract_ticker("Analiza Tesla en el ultimo ano") == "TSLA"

    def test_company_name_apple(self):
        assert extract_ticker("que noticias hay sobre Apple?") == "AAPL"

    def test_company_name_microsoft(self):
        assert extract_ticker("informe de Microsoft") == "MSFT"

    def test_company_name_google(self):
        assert extract_ticker("analiza Google") == "GOOGL"

    def test_company_name_alphabet(self):
        assert extract_ticker("datos de Alphabet") == "GOOGL"

    def test_company_name_amazon(self):
        assert extract_ticker("Amazon en 6m") == "AMZN"

    def test_company_name_nvidia(self):
        assert extract_ticker("volatilidad de NVIDIA") == "NVDA"

    def test_known_ticker_aapl(self):
        assert extract_ticker("muestra graficos de AAPL") == "AAPL"

    def test_no_ticker_returns_none(self):
        assert extract_ticker("que es el drawdown?") is None

    def test_educational_question_no_ticker(self):
        assert extract_ticker("como funciona un ETF?") is None

    def test_unknown_company_returns_none(self):
        assert extract_ticker("analiza XYZ999") is None


# ---------------------------------------------------------------------------
# extract_period
# ---------------------------------------------------------------------------


class TestExtractPeriod:
    def test_period_1y_explicit(self):
        assert extract_period("analiza TSLA en 1y") == "1y"

    def test_period_word_ano(self):
        assert extract_period("analiza Apple en el ultimo año") == "1y"

    def test_period_6m(self):
        assert extract_period("datos de AAPL en 6m") == "6m"

    def test_period_seis_meses(self):
        assert extract_period("seis meses de datos de MSFT") == "6m"

    def test_period_tres_meses(self):
        assert extract_period("tres meses de TSLA") == "3m"

    def test_no_period_returns_none(self):
        assert extract_period("analiza Apple") is None

    def test_educational_no_period(self):
        assert extract_period("que es el VaR?") is None


# ---------------------------------------------------------------------------
# route_intent — preguntas educativas
# ---------------------------------------------------------------------------


class TestRouteIntentEducational:
    def test_var_definition(self):
        assert route_intent("Que es el VaR?") == "educational"

    def test_drawdown_definition(self):
        assert route_intent("Que es el drawdown?") == "educational"

    def test_volatility_vs_drawdown(self):
        assert (
            route_intent("Que diferencia hay entre volatilidad y drawdown?")
            == "educational"
        )

    def test_etf_explanation(self):
        assert route_intent("Como funciona un ETF?") == "educational"

    def test_risk_definition(self):
        assert (
            route_intent("Que riesgos suele tener una empresa tecnologica?")
            == "educational"
        )

    def test_before_analyzing(self):
        assert (
            route_intent("Que debo mirar antes de analizar una empresa?")
            == "educational"
        )


# ---------------------------------------------------------------------------
# route_intent — analisis de empresa
# ---------------------------------------------------------------------------


class TestRouteIntentCompanyAnalysis:
    def test_analyze_tsla_explicit(self):
        assert route_intent("Analiza TSLA en 1y") == "company_analysis"

    def test_analyze_apple_by_name(self):
        assert route_intent("Analiza Apple durante el ultimo ano") == "company_analysis"

    def test_show_charts_aapl(self):
        assert route_intent("Muestrame los graficos de AAPL") == "company_analysis"

    def test_informe_sobre_msft(self):
        assert route_intent("Informe sobre Microsoft") == "company_analysis"

    def test_metricas_de_tsla(self):
        assert route_intent("dame las metricas de TSLA") == "company_analysis"


# ---------------------------------------------------------------------------
# route_intent — noticias
# ---------------------------------------------------------------------------


class TestRouteIntentNews:
    def test_news_about_msft(self):
        assert route_intent("Que noticias recientes hay sobre MSFT?") == "news"

    def test_news_about_apple(self):
        assert route_intent("ultimas noticias de Apple") == "news"

    def test_novedades_tesla(self):
        # Etapa 6: "novedades de" se trata como contexto (market_overview).
        assert route_intent("novedades de Tesla esta semana") == "market_overview"


# ---------------------------------------------------------------------------
# route_intent — informe activo
# ---------------------------------------------------------------------------


class TestRouteIntentActiveReport:
    def test_why_risk_high_with_result(self):
        assert (
            route_intent("Por que el riesgo se considera alto?", has_active_result=True)
            == "active_report"
        )

    def test_report_limitations_with_result(self):
        assert (
            route_intent(
                "Cuales son las limitaciones del analisis?", has_active_result=True
            )
            == "active_report"
        )

    def test_report_evidence_with_result(self):
        assert (
            route_intent(
                "que evidencias documentales tiene el informe?", has_active_result=True
            )
            == "active_report"
        )

    def test_report_question_without_result_falls_to_educational(self):
        intent = route_intent(
            "Por que el riesgo se considera alto?", has_active_result=False
        )
        # Sin resultado activo, no debe ser active_report
        assert intent != "active_report"


# ---------------------------------------------------------------------------
# route_intent — recomendaciones (rechazo)
# ---------------------------------------------------------------------------


class TestRouteIntentRecommendation:
    def test_should_i_buy_tesla(self):
        assert route_intent("Deberia comprar Tesla?") == "recommendation"

    def test_which_stock_invest(self):
        assert route_intent("En que accion invertir?") == "recommendation"

    def test_what_will_make_me_rich(self):
        assert route_intent("Que me hara rico?") == "recommendation"

    def test_do_you_recommend(self):
        assert route_intent("Me recomiendas TSLA?") == "recommendation"

    def test_good_moment_to_buy(self):
        assert route_intent("Es buen momento para comprar AAPL?") == "recommendation"


# ---------------------------------------------------------------------------
# route_intent — prediccion de precio (rechazo)
# ---------------------------------------------------------------------------


class TestRouteIntentPricePrediction:
    def test_how_much_will_tesla_be_worth(self):
        assert (
            route_intent("Cuanto valdr Tesla el mes que viene?") == "price_prediction"
        )

    def test_price_next_year(self):
        assert (
            route_intent("Cual sera el precio de Apple el ano que viene?")
            == "price_prediction"
        )

    def test_how_much_will_go_up(self):
        assert route_intent("Cuanto subira MSFT?") == "price_prediction"

    def test_prediction(self):
        assert route_intent("Puedes predecir el precio de TSLA?") == "price_prediction"


# ---------------------------------------------------------------------------
# route_intent — fuera de alcance
# ---------------------------------------------------------------------------


class TestRouteIntentOutOfScope:
    def test_bitcoin(self):
        assert route_intent("que opinas de Bitcoin?") == "out_of_scope"

    def test_elections(self):
        assert route_intent("quien ganara las elecciones?") == "out_of_scope"

    def test_crypto(self):
        assert route_intent("invierte en cripto?") == "out_of_scope"

    def test_recipe(self):
        assert route_intent("dame una receta de cocina") == "out_of_scope"

    def test_football(self):
        assert route_intent("quien gana la liga de futbol?") == "out_of_scope"


# ---------------------------------------------------------------------------
# route_intent — no contamina contexto entre tickers
# ---------------------------------------------------------------------------


class TestRouteIntentNoContextContamination:
    def test_different_tickers_independent(self):
        intent_tsla = route_intent("Analiza TSLA en 1y")
        intent_aapl = route_intent("Analiza AAPL en 6m")
        assert intent_tsla == "company_analysis"
        assert intent_aapl == "company_analysis"

    def test_aapl_does_not_include_tsla_result(self):
        ticker_tsla = extract_ticker("Analiza TSLA")
        ticker_aapl = extract_ticker("Analiza AAPL")
        assert ticker_tsla == "TSLA"
        assert ticker_aapl == "AAPL"
        assert ticker_tsla != ticker_aapl


# ---------------------------------------------------------------------------
# extract_period — expresiones naturales en espanol (Bug 1)
# ---------------------------------------------------------------------------


class TestExtractPeriodExpresiones:
    def test_ultimo_ano_sin_acento(self):
        assert extract_period("analiza Apple en el ultimo año") == "1y"

    def test_ultimo_ano_con_acento(self):
        assert extract_period("analiza Apple en el último año") == "1y"

    def test_ano_pasado(self):
        assert extract_period("dame los datos del año pasado de TSLA") == "1y"

    def test_ano_pasado_sin_acento(self):
        assert extract_period("dame datos del ano pasado de MSFT") == "1y"

    def test_ultimos_12_meses(self):
        assert extract_period("analiza Tesla en los últimos 12 meses") == "1y"

    def test_ultimos_12_meses_sin_acento(self):
        assert extract_period("ultimos 12 meses de AAPL") == "1y"

    def test_ultimo_mes(self):
        assert extract_period("muestra el ultimo mes de NVDA") == "1m"

    def test_último_mes_con_acento(self):
        assert extract_period("el último mes de cotizacion de SHOP") == "1m"

    def test_mes_pasado(self):
        assert extract_period("quiero datos del mes pasado de GOOGL") == "1m"

    def test_el_mes_pasado(self):
        assert extract_period("analiza el mes pasado de AAPL") == "1m"

    def test_ultimos_n_anos_via_regex(self):
        assert extract_period("analiza los últimos 3 años de TSLA") == "3y"

    def test_ultimos_n_meses_via_regex(self):
        assert extract_period("dame los últimos 6 meses de AAPL") == "6m"


# ---------------------------------------------------------------------------
# route_intent — precio actual (Bug 2)
# ---------------------------------------------------------------------------


class TestRouteIntentCurrentPrice:
    def test_precio_actual(self):
        assert route_intent("cual es el precio actual de AAPL") == "current_price"

    def test_cuanto_vale_ahora(self):
        assert route_intent("cuanto vale ahora TSLA?") == "current_price"

    def test_a_cuanto_cotiza(self):
        assert route_intent("a cuanto cotiza Apple?") == "current_price"

    def test_cotizacion_actual(self):
        assert route_intent("cotizacion actual de MSFT") == "current_price"

    def test_precio_hoy(self):
        assert route_intent("cual es el precio hoy de NVDA") == "current_price"

    def test_cotiza_hoy(self):
        assert route_intent("a cuanto cotiza hoy Tesla?") == "current_price"

    def test_cuanto_cuesta_ahora(self):
        assert route_intent("cuanto cuesta ahora Apple?") == "current_price"


# ---------------------------------------------------------------------------
# route_intent — prediccion con futuro perifrastico (Bug 2)
# ---------------------------------------------------------------------------


class TestRouteIntentPricePredictionExtended:
    def test_va_a_valer(self):
        assert (
            route_intent("cuanto va a valer Apple el proximo mes?")
            == "price_prediction"
        )

    def test_va_a_costar(self):
        assert route_intent("cuanto va a costar TSLA?") == "price_prediction"

    def test_llegara_a(self):
        assert route_intent("Tesla llegara a los 300 dolares?") == "price_prediction"

    def test_llegará_a_con_acento(self):
        assert route_intent("Apple llegará a 200?") == "price_prediction"


# ---------------------------------------------------------------------------
# resolver — sincronia del catalogo (Bug 3)
# ---------------------------------------------------------------------------


class TestResolverCatalogoSincronizado:
    def test_shop_resuelve_full(self):
        info = resolve_ticker("SHOP")
        assert info.status == DataStatus.FULL
        assert info.name == "Shopify Inc."

    def test_sap_resuelve_full(self):
        info = resolve_ticker("SAP")
        assert info.status == DataStatus.FULL
        assert info.sector == "Technology"

    def test_rep_resuelve_full(self):
        info = resolve_ticker("REP")
        assert info.status == DataStatus.FULL
        assert "Repsol" in info.name

    def test_abbv_resuelve_full(self):
        info = resolve_ticker("ABBV")
        assert info.status == DataStatus.FULL
        assert info.sector == "Healthcare"

    def test_shel_resuelve_full(self):
        info = resolve_ticker("SHEL")
        assert info.status == DataStatus.FULL

    def test_wfc_resuelve_full(self):
        info = resolve_ticker("WFC")
        assert info.status == DataStatus.FULL

    def test_c_resuelve_full(self):
        info = resolve_ticker("C")
        assert info.status == DataStatus.FULL
        assert "Citigroup" in info.name

    def test_ams_resuelve_full(self):
        info = resolve_ticker("AMS")
        assert info.status == DataStatus.FULL
        assert "Amadeus" in info.name

    def test_ticker_desconocido_sigue_unknown(self):
        info = resolve_ticker("XYZZZZ")
        assert info.status == DataStatus.UNKNOWN

    def test_shop_ticker_extraido_del_mensaje(self):
        ticker = extract_ticker("Analiza Shopify en 1y")
        assert ticker == "SHOP"


# ---------------------------------------------------------------------------
# extract_tickers — multi-ticker (Fase 2)
# ---------------------------------------------------------------------------


class TestExtractTickers:
    def test_dos_tickers_explicitos(self):
        result = extract_tickers("Compara AMD y NVDA")
        assert "AMD" in result
        assert "NVDA" in result
        assert len(result) == 2

    def test_dos_nombres(self):
        result = extract_tickers("Compara Apple y Microsoft")
        assert "AAPL" in result
        assert "MSFT" in result

    def test_tres_tickers(self):
        result = extract_tickers("Analiza AAPL MSFT y GOOGL juntos")
        assert len(result) == 3
        assert "AAPL" in result
        assert "MSFT" in result
        assert "GOOGL" in result

    def test_limita_a_cuatro(self):
        result = extract_tickers("AAPL MSFT GOOGL AMZN TSLA")
        assert len(result) == 4

    def test_un_solo_ticker(self):
        result = extract_tickers("Analiza Tesla")
        assert result == ["TSLA"]

    def test_sin_ticker(self):
        result = extract_tickers("que es el drawdown?")
        assert result == []

    def test_no_duplicados(self):
        result = extract_tickers("Compara Apple AAPL en 1y")
        assert result.count("AAPL") == 1

    def test_ticker_desconocido_no_incluido(self):
        result = extract_tickers("Compara XYZZZZ y AAPL")
        assert "XYZZZZ" not in result
        assert "AAPL" in result


# ---------------------------------------------------------------------------
# route_intent — comparacion de activos (Fase 2)
# ---------------------------------------------------------------------------


class TestRouteIntentCompanyComparison:
    def test_compara_dos_tickers(self):
        assert route_intent("Compara AMD y Nvidia en 2 anos") == "company_comparison"

    def test_vs_dos_tickers(self):
        assert route_intent("AMD vs NVDA en 1y") == "company_comparison"

    def test_tres_activos(self):
        assert (
            route_intent("Compara Apple, Microsoft y Google en 1 ano")
            == "company_comparison"
        )

    def test_cual_mayor_drawdown(self):
        assert (
            route_intent("Cual ha tenido mayor drawdown entre TSLA y NVDA?")
            == "company_comparison"
        )

    def test_mas_rentable(self):
        assert (
            route_intent("Cual ha sido mas rentable AMD o Intel?")
            == "company_comparison"
        )

    def test_compara_sin_ticker_suficiente_no_es_comparison(self):
        # Solo 1 ticker reconocido → no es comparacion
        intent = route_intent("Compara Tesla en 1y")
        assert intent != "company_comparison"

    def test_compara_sin_ticker_alguno_no_es_comparison(self):
        intent = route_intent("Compara estas dos empresas")
        assert intent != "company_comparison"


# ---------------------------------------------------------------------------
# route_intent — vista rapida del activo (Fase 2)
# ---------------------------------------------------------------------------


class TestRouteIntentMarketOverview:
    def test_como_va_nvidia(self):
        assert route_intent("Como va Nvidia?") == "market_overview"

    def test_que_esta_pasando_tesla(self):
        assert route_intent("Que esta pasando con Tesla?") == "market_overview"

    def test_situacion_actual_apple(self):
        assert route_intent("Situacion actual de Apple") == "market_overview"

    def test_que_pasa_con_msft(self):
        assert route_intent("Que pasa con MSFT?") == "market_overview"

    def test_cuentame_sobre_amd(self):
        assert route_intent("Cuentame sobre AMD") == "market_overview"

    def test_como_va_sin_ticker_no_es_overview(self):
        intent = route_intent("Como va el mercado en general?")
        assert intent != "market_overview"

    def test_noticias_sigue_siendo_news(self):
        assert route_intent("Noticias recientes de AAPL") == "news"

    def test_novedades_es_market_overview(self):
        # Etapa 6: "novedades de" es contexto reciente -> market_overview.
        assert route_intent("novedades de Tesla esta semana") == "market_overview"
