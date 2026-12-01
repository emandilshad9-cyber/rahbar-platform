"""Unit tests for the gold and FX provider adapters."""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from app.services.adapters import fx_rate, gold_price, market_factory, provider_http
from app.services.adapters.provider_http import ProviderError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
METALS_FIXTURE = FIXTURES / "metals_dev_latest_raw.json"
ER_API_FIXTURE = FIXTURES / "er_api_latest_raw.json"

FAKE_GOLD_API_KEY = "fake-provider-credential-12345"


def load_fixture(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def no_sleep(_seconds: float) -> None:
    return None


class TestFixturesAreSafe:
    def test_fixtures_exist(self):
        assert METALS_FIXTURE.is_file()
        assert ER_API_FIXTURE.is_file()

    @pytest.mark.parametrize("path", [METALS_FIXTURE, ER_API_FIXTURE])
    def test_fixture_contains_no_api_key(self, path):
        text = path.read_text(encoding="utf-8").lower()
        for marker in ("api_key", "apikey", "api-key", "secret", "token"):
            assert marker not in text


class TestGoldPayloadParsing:
    def test_real_fixture_reads_metals_gold_as_decimal(self):
        quote = gold_price.parse_gold_payload(load_fixture(METALS_FIXTURE))

        assert quote.usd_per_oz == Decimal("3653.235")
        assert isinstance(quote.usd_per_oz, Decimal)
        assert quote.provider == "metals.dev"

    def test_fixture_is_quoted_in_usd_per_troy_ounce(self):
        payload = load_fixture(METALS_FIXTURE)

        assert payload["currency"] == "USD"
        assert payload["unit"] == "toz"

    def test_gold_price_is_in_plausible_spot_range(self):
        quote = gold_price.parse_gold_payload(load_fixture(METALS_FIXTURE))

        assert Decimal("500") < quote.usd_per_oz < Decimal("20000")

    def test_metals_dev_pkr_field_is_never_used_as_fx(self):
        payload = load_fixture(METALS_FIXTURE)
        inverted = payload["currencies"]["PKR"]

        assert inverted < Decimal("1")
        quote = gold_price.parse_gold_payload(payload)
        assert quote.usd_per_oz != inverted

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"metals": None},
            {"metals": []},
            {"metals": {}},
            {"metals": {"silver": Decimal("50")}},
            {"metals": {"gold": None}},
            {"metals": {"gold": "abc"}},
            {"metals": {"gold": Decimal("0")}},
            {"metals": {"gold": Decimal("-10")}},
            {"metals": {"gold": True}},
            {"metals": {"gold": Decimal("NaN")}},
            {"metals": {"gold": Decimal("Infinity")}},
        ],
    )
    def test_malformed_or_non_positive_payload_raises_provider_error(self, payload):
        with pytest.raises(ProviderError):
            gold_price.parse_gold_payload(payload)

    def test_integer_price_is_accepted(self):
        quote = gold_price.parse_gold_payload({"metals": {"gold": 3600}})

        assert quote.usd_per_oz == Decimal("3600")


class TestFxPayloadParsing:
    def test_real_fixture_reads_rates_pkr_without_inversion(self):
        quote = fx_rate.parse_fx_payload(load_fixture(ER_API_FIXTURE))

        assert quote.usd_pkr == Decimal("276.488833")
        assert isinstance(quote.usd_pkr, Decimal)
        assert quote.provider == "open.er-api.com"

    def test_rate_is_pkr_per_usd_not_inverted(self):
        quote = fx_rate.parse_fx_payload(load_fixture(ER_API_FIXTURE))

        assert Decimal("200") < quote.usd_pkr < Decimal("400")

    def test_base_code_is_usd(self):
        assert load_fixture(ER_API_FIXTURE)["base_code"] == "USD"

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"result": "error", "base_code": "USD", "rates": {"PKR": Decimal("276")}},
            {"result": "success", "base_code": "EUR", "rates": {"PKR": Decimal("276")}},
            {"result": "success", "base_code": "USD", "rates": None},
            {"result": "success", "base_code": "USD", "rates": {}},
            {"result": "success", "base_code": "USD", "rates": {"PKR": Decimal("0")}},
            {"result": "success", "base_code": "USD", "rates": {"PKR": Decimal("-5")}},
            {"result": "success", "base_code": "USD", "rates": {"PKR": "nonsense"}},
        ],
    )
    def test_malformed_payload_raises_provider_error(self, payload):
        with pytest.raises(ProviderError):
            fx_rate.parse_fx_payload(payload)


class TestMockAdapters:
    def test_mock_gold_returns_deterministic_decimal(self):
        first = gold_price.MockGoldAdapter().fetch()
        second = gold_price.MockGoldAdapter().fetch()

        assert first.usd_per_oz == second.usd_per_oz
        assert isinstance(first.usd_per_oz, Decimal)
        assert first.usd_per_oz > 0

    def test_mock_fx_returns_deterministic_decimal(self):
        first = fx_rate.MockFxAdapter().fetch()
        second = fx_rate.MockFxAdapter().fetch()

        assert first.usd_pkr == second.usd_pkr
        assert isinstance(first.usd_pkr, Decimal)
        assert Decimal("200") < first.usd_pkr < Decimal("400")

    def test_mock_values_are_overridable(self):
        assert gold_price.MockGoldAdapter(Decimal("4000")).fetch().usd_per_oz == Decimal("4000")
        assert fx_rate.MockFxAdapter(Decimal("300")).fetch().usd_pkr == Decimal("300")

    def test_mocks_satisfy_the_protocols(self):
        assert isinstance(gold_price.MockGoldAdapter(), gold_price.GoldPriceAdapter)
        assert isinstance(fx_rate.MockFxAdapter(), fx_rate.FxAdapter)


class TestLiveAdaptersSatisfyProtocols:
    def test_metals_dev_adapter_is_a_gold_adapter(self):
        adapter = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY)

        assert isinstance(adapter, gold_price.GoldPriceAdapter)

    def test_er_api_adapter_is_an_fx_adapter(self):
        assert isinstance(fx_rate.ErApiFxAdapter(), fx_rate.FxAdapter)


class TestProviderFactory:
    def test_mock_providers_by_default(self, settings_factory):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
        )

        assert isinstance(market_factory.build_gold_adapter(settings), gold_price.MockGoldAdapter)
        assert isinstance(market_factory.build_fx_adapter(settings), fx_rate.MockFxAdapter)

    def test_metals_dev_selected_by_settings(self, settings_factory):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            GOLD_PROVIDER="metals_dev",
            GOLD_API_KEY=FAKE_GOLD_API_KEY,
        )

        assert isinstance(
            market_factory.build_gold_adapter(settings), gold_price.MetalsDevGoldAdapter
        )

    def test_er_api_selected_by_settings(self, settings_factory):
        settings = settings_factory(
            DATABASE_URL="postgresql+psycopg://rahbar:rahbar@localhost:5432/rahbar",
            FIREBASE_PROJECT_ID="test-project",
            FX_PROVIDER="er_api",
        )

        assert isinstance(market_factory.build_fx_adapter(settings), fx_rate.ErApiFxAdapter)


class TestHttpFailureHandling:
    """Every transport failure maps to ProviderError and leaks no secret."""

    def assert_no_secret_anywhere(self, caplog, error: ProviderError) -> None:
        logged = "\n".join(record.getMessage() for record in caplog.records)
        logged += "\n".join(str(record.__dict__) for record in caplog.records)
        assert FAKE_GOLD_API_KEY not in logged
        assert "api_key" not in logged
        assert "metals.dev/v1" not in logged
        assert FAKE_GOLD_API_KEY not in str(error)
        assert FAKE_GOLD_API_KEY not in error.message
        assert "api_key" not in error.message

    @pytest.mark.parametrize(
        "exception",
        [
            httpx.ConnectTimeout("timed out"),
            httpx.ReadTimeout("timed out"),
            httpx.ConnectError("refused"),
            httpx.RemoteProtocolError("broken"),
        ],
    )
    def test_transport_errors_map_to_provider_error(self, monkeypatch, caplog, exception):
        def raise_error(self, url, params=None):
            raise exception

        monkeypatch.setattr(httpx.Client, "get", raise_error)
        adapter = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep)

        with caplog.at_level(logging.WARNING), pytest.raises(ProviderError) as exc_info:
            adapter.fetch()

        self.assert_no_secret_anywhere(caplog, exc_info.value)

    @pytest.mark.parametrize("status_code", [400, 401, 403, 429, 500, 502, 503])
    def test_error_status_codes_map_to_provider_error(self, monkeypatch, caplog, status_code):
        def fake_get(self, url, params=None):
            return httpx.Response(
                status_code, text="boom", request=httpx.Request("GET", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "get", fake_get)
        adapter = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep)

        with caplog.at_level(logging.WARNING), pytest.raises(ProviderError) as exc_info:
            adapter.fetch()

        self.assert_no_secret_anywhere(caplog, exc_info.value)

    @pytest.mark.parametrize("body", ["", "   ", "not json", "[]", "null", '{"partial":'])
    def test_malformed_bodies_map_to_provider_error(self, monkeypatch, caplog, body):
        def fake_get(self, url, params=None):
            return httpx.Response(
                200, text=body, request=httpx.Request("GET", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "get", fake_get)
        adapter = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep)

        with caplog.at_level(logging.WARNING), pytest.raises(ProviderError) as exc_info:
            adapter.fetch()

        self.assert_no_secret_anywhere(caplog, exc_info.value)

    def test_only_exception_class_name_is_logged(self, monkeypatch, caplog):
        def raise_error(self, url, params=None):
            raise httpx.ConnectTimeout("connecting to https://api.metals.dev?api_key=LEAK")

        monkeypatch.setattr(httpx.Client, "get", raise_error)
        adapter = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep)

        with caplog.at_level(logging.WARNING), pytest.raises(ProviderError):
            adapter.fetch()

        blob = "\n".join(str(record.__dict__) for record in caplog.records)
        assert "ConnectTimeout" in blob
        assert "LEAK" not in blob
        assert "connecting to" not in blob

    def test_fx_transport_error_maps_to_provider_error(self, monkeypatch, caplog):
        def raise_error(self, url, params=None):
            raise httpx.ConnectError("refused")

        monkeypatch.setattr(httpx.Client, "get", raise_error)

        with caplog.at_level(logging.WARNING), pytest.raises(ProviderError) as exc_info:
            fx_rate.ErApiFxAdapter(sleep=no_sleep).fetch()

        assert exc_info.value.provider == "open.er-api.com"
        assert exc_info.value.status_code == 503

    def test_retries_until_max_attempts(self, monkeypatch):
        calls = {"count": 0}

        def raise_error(self, url, params=None):
            calls["count"] += 1
            raise httpx.ConnectError("refused")

        monkeypatch.setattr(httpx.Client, "get", raise_error)

        with pytest.raises(ProviderError):
            gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep).fetch()

        assert calls["count"] == provider_http.MAX_ATTEMPTS

    def test_succeeds_after_a_transient_failure(self, monkeypatch):
        calls = {"count": 0}
        body = METALS_FIXTURE.read_text(encoding="utf-8")

        def flaky_get(self, url, params=None):
            calls["count"] += 1
            if calls["count"] == 1:
                raise httpx.ConnectError("refused")
            return httpx.Response(
                200, text=body, request=httpx.Request("GET", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "get", flaky_get)
        quote = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep).fetch()

        assert quote.usd_per_oz == Decimal("3653.235")
        assert calls["count"] == 2

    def test_live_fetch_parses_real_fixture_body(self, monkeypatch):
        body = ER_API_FIXTURE.read_text(encoding="utf-8")

        def fake_get(self, url, params=None):
            return httpx.Response(
                200, text=body, request=httpx.Request("GET", "https://example.invalid")
            )

        monkeypatch.setattr(httpx.Client, "get", fake_get)
        quote = fx_rate.ErApiFxAdapter(sleep=no_sleep).fetch()

        assert quote.usd_pkr == Decimal("276.488833")

    def test_json_numbers_never_become_floats(self, monkeypatch):
        def fake_get(self, url, params=None):
            return httpx.Response(
                200,
                text='{"metals": {"gold": 3653.235}}',
                request=httpx.Request("GET", "https://example.invalid"),
            )

        monkeypatch.setattr(httpx.Client, "get", fake_get)
        quote = gold_price.MetalsDevGoldAdapter(api_key=FAKE_GOLD_API_KEY, sleep=no_sleep).fetch()

        assert isinstance(quote.usd_per_oz, Decimal)
        assert quote.usd_per_oz == Decimal("3653.235")
        assert str(quote.usd_per_oz) == "3653.235"
        assert quote.usd_per_oz != Decimal(3653.235)


class TestBackoff:
    def test_backoff_grows_and_stays_bounded(self):
        first = provider_http._backoff_seconds(1)
        second = provider_http._backoff_seconds(2)

        assert 0.5 <= first < 0.75
        assert 1.0 <= second < 1.25
