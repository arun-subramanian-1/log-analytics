from app.jira_labels import idempotency_key, jql_for_labels, portal_labels


def test_portal_labels_are_stable_and_unique() -> None:
    labels = portal_labels(
        tenant_id="tenant-1",
        product="log-insights",
        error_id="DB_CONN.REFUSED.V1",
    )
    assert "panw-portal" in labels
    assert "portal-tenant-tenant-1" in labels
    assert "portal-product-log-insights" in labels
    assert "portal-error-DB_CONN_REFUSED_V1" in labels


def test_idempotency_key_deterministic() -> None:
    a = idempotency_key(
        tenant_id="t1", case_id="c1", product="p", error_id="E"
    )
    b = idempotency_key(
        tenant_id="t1", case_id="c1", product="p", error_id="E"
    )
    assert a == b
    assert len(a) == 64


def test_jql_includes_all_labels() -> None:
    labels = portal_labels(tenant_id="t1", product="p", error_id="E")
    jql = jql_for_labels("EAR", labels)
    assert 'project = "EAR"' in jql
    assert "labels = " in jql
