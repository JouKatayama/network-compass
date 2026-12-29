import json
from pathlib import Path

from app.commands.export_openapi import (
    DEFAULT_OUTPUT,
    canonical_openapi_bytes,
    canonical_openapi_json,
)


def test_openapi_artifact_is_current_and_scoped_to_nc016() -> None:
    rendered = canonical_openapi_json()
    # UTF-8 with LF, byte for byte, so the check means the same on Windows and on CI.
    assert Path(DEFAULT_OUTPUT).read_bytes() == canonical_openapi_bytes()
    document = json.loads(rendered)

    assert set(document["paths"]) == {
        "/health",
        "/health/ready",
        "/api/v1/interactions",
        "/api/v1/me",
        "/api/v1/me/action-outcomes",
        "/api/v1/me/business-networking-candidates",
        "/api/v1/me/collaboration-outcomes",
        "/api/v1/me/home-feed",
        "/api/v1/me/insights",
        "/api/v1/me/network",
        "/api/v1/me/network/expand",
        "/api/v1/me/network-gaps",
        "/api/v1/me/network-health",
        "/api/v1/me/network-ramp",
        "/api/v1/me/profile-view-sharing",
        "/api/v1/me/profile-views",
        "/api/v1/me/recommendations",
        "/api/v1/me/recommendations/feedback",
        "/api/v1/me/skills",
        "/api/v1/me/skills/{skill_id}",
        "/api/v1/people/locations",
        "/api/v1/people/me",
        "/api/v1/people/{personId}",
        "/api/v1/people/search",
        "/api/v1/scout/search",
        "/api/v1/skills",
        "/api/v1/tste/audit",
        "/api/v1/tste/me/activity",
        "/api/v1/tste/me/decisions",
        "/api/v1/tste/me/preferences",
        "/api/v1/tste/me/preferences/revoke",
        "/api/v1/tste/me/profile",
        "/api/v1/tste/me/support-offers",
        "/api/v1/tste/me/support-offers/{offer_id}",
        "/api/v1/tste/me/support-offers/{offer_id}/revoke",
        "/api/v1/tste/me/support-requests",
        "/api/v1/tste/me/support-requests/{request_id}/answer",
        "/api/v1/tste/me/support-requests/{request_id}/revoke",
        "/api/v1/tste/scenarios/{run_id}/capacity",
        "/api/v1/tste/scenarios/{run_id}/support-requests",
        "/api/v1/tste/scenarios/{run_id}/support-requests/{request_id}/withdraw",
        "/api/v1/tste/datasets",
        "/api/v1/tste/datasets/{dataset_id}/export",
        "/api/v1/tste/datasets/{dataset_id}/kpi",
        "/api/v1/tste/datasets/{dataset_id}/overview",
        "/api/v1/tste/datasets/{dataset_id}/roles/{role_id}",
        "/api/v1/tste/datasets/{dataset_id}/scenarios",
        "/api/v1/tste/scenarios/{run_id}",
        "/api/v1/tste/scenarios/{run_id}/decisions",
        "/api/v1/tste/scenarios/{run_id}/evaluate-team",
        "/api/v1/tste/scenarios/{run_id}/recompute",
        "/api/v1/tste/decisions/{decision_id}/confirmations",
    }
    for path in (
        "/api/v1/me/network",
        "/api/v1/people/{personId}",
        "/api/v1/people/search",
    ):
        operation = document["paths"][path]["get"]
        parameters = operation["parameters"]
        assert any(parameter["name"] == "X-Network-Compass-Persona" for parameter in parameters)
        for error_status in ("401", "422", "500"):
            response_schema = operation["responses"][error_status]["content"]["application/json"][
                "schema"
            ]
            assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    expansion = document["paths"]["/api/v1/me/network/expand"]["post"]
    assert any(
        parameter["name"] == "X-Network-Compass-Persona" for parameter in expansion["parameters"]
    )
    for error_status in ("400", "401", "422", "500"):
        response_schema = expansion["responses"][error_status]["content"]["application/json"][
            "schema"
        ]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    capture = document["paths"]["/api/v1/interactions"]["post"]
    assert any(
        parameter["name"] == "X-Network-Compass-Persona" for parameter in capture["parameters"]
    )
    assert set(capture["responses"]) == {"200", "201", "400", "401", "404", "409", "422", "500"}
    for error_status in ("400", "401", "404", "409", "422", "500"):
        response_schema = capture["responses"][error_status]["content"]["application/json"][
            "schema"
        ]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    recommendations = document["paths"]["/api/v1/me/recommendations"]["get"]
    assert any(
        parameter["name"] == "X-Network-Compass-Persona"
        for parameter in recommendations["parameters"]
    )
    for error_status in ("401", "422", "500"):
        response_schema = recommendations["responses"][error_status]["content"]["application/json"][
            "schema"
        ]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    home_feed = document["paths"]["/api/v1/me/home-feed"]["get"]
    assert any(
        parameter["name"] == "X-Network-Compass-Persona" for parameter in home_feed["parameters"]
    )
    for error_status in ("401", "422", "500"):
        response_schema = home_feed["responses"][error_status]["content"]["application/json"][
            "schema"
        ]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    network_ramp = document["paths"]["/api/v1/me/network-ramp"]["get"]
    assert any(
        parameter["name"] == "X-Network-Compass-Persona" for parameter in network_ramp["parameters"]
    )
    for error_status in ("401", "422", "500"):
        response_schema = network_ramp["responses"][error_status]["content"]["application/json"][
            "schema"
        ]
        assert response_schema == {"$ref": "#/components/schemas/ErrorResponseSchema"}

    serialized = json.dumps(document)
    for later_path in ("/me/networking-profile",):
        assert later_path not in serialized
