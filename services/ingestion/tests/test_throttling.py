from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import yaml

from app.throttling import (
    SourceUrlRule,
    ThrottleRule,
    compute_source_url,
    evaluate_throttle,
    load_rules,
    load_source_url_rules,
    resolve_source_url,
    select_rule,
    select_source_url_template,
)
from portal_shared.config import get_settings


@pytest.mark.asyncio
async def test_select_most_specific_rule() -> None:
    rules = [
        ThrottleRule("log-insights", "*", "DB_CONN.REFUSED.V1", 10),
        ThrottleRule("*", "*", "*", 100),
    ]
    rule = select_rule(rules, product="log-insights", version="1.5.0", error_id="DB_CONN.REFUSED.V1")
    assert rule.cap_per_hour == 10


def test_user_reported_throttle_rule_is_lower_than_default() -> None:
    """user.reported.* needs its own cap so a stuck UI button doesn't drown
    the per-tenant 'real exception' budget."""
    rules = load_rules()
    user_rule = select_rule(
        rules, product="any-product", version="1.0", error_id="user.reported.login_slow"
    )
    default_rule = select_rule(
        rules, product="any-product", version="1.0", error_id="UNRELATED.ERROR"
    )
    assert user_rule.cap_per_hour < default_rule.cap_per_hour, (
        "user.reported.* should throttle harder than the catch-all"
    )


@pytest.mark.asyncio
async def test_throttle_count_only_after_cap() -> None:
    settings = get_settings()
    rules = [ThrottleRule("*", "*", "*", 2)]
    d1 = await evaluate_throttle(
        settings,
        tenant_id="t1",
        product="p",
        version="1.0",
        error_id="E1",
        rules=rules,
        use_memory=True,
    )
    assert d1.decision == "collect"
    await evaluate_throttle(
        settings, tenant_id="t1", product="p", version="1.0", error_id="E1", rules=rules, use_memory=True
    )
    d3 = await evaluate_throttle(
        settings, tenant_id="t1", product="p", version="1.0", error_id="E1", rules=rules, use_memory=True
    )
    assert d3.decision == "count_only"


def test_load_rules_has_default() -> None:
    rules = load_rules()
    assert len(rules) >= 1


def test_load_rules_missing_file_returns_default(tmp_path: Path) -> None:
    rules = load_rules(tmp_path / "missing.yaml")
    assert len(rules) == 1
    assert rules[0].cap_per_hour == 100


def test_load_rules_from_yaml(tmp_path: Path) -> None:
    rules_path = tmp_path / "throttling.yaml"
    rules_path.write_text(
        yaml.dump([{"match": {"product": "p", "version": "*", "error_id": "E"}, "cap_per_hour": 7}])
    )
    rules = load_rules(rules_path)
    assert rules[0].cap_per_hour == 7


def test_select_rule_version_gte_prefix() -> None:
    rules = [ThrottleRule("p", ">=1.4.0", "*", 5)]
    assert select_rule(rules, product="p", version="1.5.0", error_id="E").cap_per_hour == 5
    assert select_rule(rules, product="p", version="1.3.0", error_id="E").cap_per_hour == 100


def test_select_rule_version_wildcard_fnmatch() -> None:
    rules = [ThrottleRule("p", "1.4.*", "*", 3)]
    assert select_rule(rules, product="p", version="1.4.9", error_id="E").cap_per_hour == 3


def test_select_rule_default_when_no_match() -> None:
    rules = [ThrottleRule("other", "*", "*", 5)]
    rule = select_rule(rules, product="p", version="1.0", error_id="E")
    assert rule.cap_per_hour == 100


@pytest.mark.asyncio
async def test_evaluate_throttle_redis_fallback_to_memory() -> None:
    settings = get_settings()
    rules = [ThrottleRule("*", "*", "*", 10)]
    with patch("app.throttling.counter_incr", new_callable=AsyncMock) as mock_incr:
        mock_incr.side_effect = RuntimeError("redis down")
        decision = await evaluate_throttle(
            settings,
            tenant_id="t-fallback",
            product="p",
            version="1.0",
            error_id="E-fallback",
            rules=rules,
            use_memory=False,
        )
    assert decision.decision == "collect"


def test_compute_source_url_substitutes_placeholders() -> None:
    url = compute_source_url(
        template="https://git/{product}/blob/{commit_sha}/{path}#L{line}",
        commit_sha="abc",
        product="log-insights",
        callsite_file="src/main.py",
        callsite_line=42,
    )
    assert url == "https://git/log-insights/blob/abc/src/main.py#L42"


def test_compute_source_url_returns_none_without_template() -> None:
    assert (
        compute_source_url(
            template=None,
            commit_sha="abc",
            product="p",
            callsite_file=None,
            callsite_line=None,
        )
        is None
    )


def test_select_rule_skips_non_matching_error_id() -> None:
    rules = [ThrottleRule("p", "*", "OTHER", 5)]
    assert select_rule(rules, product="p", version="1.0", error_id="E").cap_per_hour == 100


# ---- Server-side source-url resolver ---------------------------------------


def test_select_source_url_template_most_specific_wins() -> None:
    rules = [
        SourceUrlRule(tenant="acme", product="*", template="acme:{path}"),
        SourceUrlRule(tenant="*", product="*", template="default:{path}"),
    ]
    assert (
        select_source_url_template(rules, tenant_id="acme", product="anything")
        == "acme:{path}"
    )
    assert (
        select_source_url_template(rules, tenant_id="other", product="anything")
        == "default:{path}"
    )


def test_select_source_url_template_returns_none_when_no_rules() -> None:
    assert select_source_url_template([], tenant_id="t", product="p") is None


def test_resolve_source_url_uses_server_side_template() -> None:
    rules = [
        SourceUrlRule(
            tenant="*",
            product="*",
            template="https://git/{product}/blob/{commit_sha}/{path}#L{line}",
        )
    ]
    url = resolve_source_url(
        tenant_id="t1",
        product="log-insights",
        commit_sha="abc",
        callsite_file="src/main.py",
        callsite_line=42,
        rules=rules,
    )
    assert url == "https://git/log-insights/blob/abc/src/main.py#L42"


def test_resolve_source_url_returns_none_without_commit_sha() -> None:
    rules = [SourceUrlRule(tenant="*", product="*", template="{path}")]
    assert (
        resolve_source_url(
            tenant_id="t1",
            product="p",
            commit_sha=None,
            callsite_file="f",
            callsite_line=1,
            rules=rules,
        )
        is None
    )


def test_resolve_source_url_returns_none_when_no_matching_rule() -> None:
    rules = [SourceUrlRule(tenant="acme", product="*", template="acme:{path}")]
    assert (
        resolve_source_url(
            tenant_id="other",
            product="p",
            commit_sha="abc",
            callsite_file="f",
            callsite_line=1,
            rules=rules,
        )
        is None
    )


def test_load_source_url_rules_from_yaml(tmp_path: Path) -> None:
    rules_path = tmp_path / "source_url_templates.yaml"
    rules_path.write_text(
        yaml.dump(
            [
                {
                    "match": {"tenant": "acme", "product": "p"},
                    "template": "acme:{path}",
                },
                {
                    "match": {"tenant": "*", "product": "*"},
                    "template": "default:{path}",
                },
            ]
        )
    )
    rules = load_source_url_rules(rules_path)
    assert len(rules) == 2
    assert rules[0].tenant == "acme"


def test_load_source_url_rules_missing_file_returns_empty(tmp_path: Path) -> None:
    assert load_source_url_rules(tmp_path / "missing.yaml") == []
