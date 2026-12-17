import io
import json
import urllib.error
from unittest import mock

import pytest

from coadesk.guidelines import llm
from coadesk.guidelines.models import GuidelineSection

pytestmark = pytest.mark.django_db


@pytest.fixture
def sections():
    return list(GuidelineSection.objects.filter(number__in=["2.3", "2.4", "12.1"]))


@pytest.fixture
def enabled(settings):
    settings.COADESK_LLM_URL = "http://127.0.0.1:11434/v1/"
    settings.COADESK_LLM_MODEL = "test-model"
    from django.core.cache import cache

    cache.clear()
    return settings


def fake_response(content: str):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())


def test_disabled_by_default(sections):
    assert not llm.is_enabled()
    assert llm.suggest_sections("anything", sections) == []


def test_endpoint_accepts_base_or_full_url(enabled):
    assert llm.endpoint() == "http://127.0.0.1:11434/v1/chat/completions"
    enabled.COADESK_LLM_URL = "http://host/v1/chat/completions"
    assert llm.endpoint() == "http://host/v1/chat/completions"


def test_parses_suggestions_and_ignores_unknown_sections(enabled, sections):
    content = 'Sure! {"sections": [{"number": "2.4", "reason": "storms"}, {"number": "9.9", "reason": "x"}, {"number": "2.4"}]}'
    with mock.patch("urllib.request.urlopen", return_value=fake_response(content)) as urlopen:
        result = llm.suggest_sections("add storm windows", sections)
    assert result == [llm.Suggestion("2.4", "storms")]
    request = urlopen.call_args.args[0]
    payload = json.loads(request.data)
    assert payload["model"] == "test-model"
    assert "2.3 Replacement windows" in payload["messages"][1]["content"]

    with mock.patch("urllib.request.urlopen") as again:
        cached = llm.suggest_sections("add storm windows", sections)
    assert cached == result
    again.assert_not_called()


def test_network_errors_raise_llm_error(enabled, sections):
    with (
        mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("refused")),
        pytest.raises(llm.LLMError, match="Could not reach"),
    ):
        llm.suggest_sections("x", sections)


@pytest.mark.parametrize("content", ["no json here", "{not json}"])
def test_bad_model_output_raises(enabled, sections, content):
    with (
        mock.patch("urllib.request.urlopen", return_value=fake_response(content)),
        pytest.raises(llm.LLMError),
    ):
        llm.suggest_sections("y", sections)


def test_unexpected_response_shape(enabled, sections):
    response = io.BytesIO(b'{"oops": true}')
    with mock.patch("urllib.request.urlopen", return_value=response), pytest.raises(llm.LLMError):
        llm.suggest_sections("z", sections)
