from app.intelligence.provider import (
    DeterministicNLPProvider,
    OpenAINLPProvider,
    XAINLPProvider,
    get_nlp_provider,
)
from app.status import FEATURE_STATUS, PLANNED


def test_default_provider_is_deterministic():
    provider = get_nlp_provider("deterministic")
    assert isinstance(provider, DeterministicNLPProvider)
    result = provider.classify("I have to drive 30 minutes for dessert.", rating=2)
    assert result["travel_minutes"] == 30
    assert result["provider"] == "deterministic-lexicon-v1"


def test_openai_and_xai_stubs_do_not_call_remote_and_keep_labels():
    text = "I wish they stayed open late. I would pay extra."
    baseline = DeterministicNLPProvider().classify(text, rating=3)
    for stub in (OpenAINLPProvider(), XAINLPProvider()):
        out = stub.classify(text, rating=3)
        assert out["remote_call"] is False
        assert out["provider_status"] == "planned"
        assert out["willingness_to_pay"] == baseline["willingness_to_pay"]
        assert out["requests"] == baseline["requests"]


def test_health_exposes_feature_status(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["feature_status"]["auth_tenant_isolation"] == FEATURE_STATUS["auth_tenant_isolation"]
    assert body["feature_status"]["openai_adapter"] == PLANNED
    assert body["public_deployment"] == "not_authorized"
