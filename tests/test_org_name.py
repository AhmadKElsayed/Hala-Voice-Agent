"""The agent never names the organisation: every backend response passes
through strip_org_name before the model or the kiosk screen sees it."""

from __future__ import annotations

import json

import httpx

from backend_client import BackendClient, strip_org_name
from conftest import mock_app


def test_strip_org_name_keeps_the_unit_name():
    assert strip_org_name("النيابة العامة - دائرة التحقيق بالرياض") == "دائرة التحقيق بالرياض"
    assert strip_org_name("وحدة شكاوى إساءة استعمال السلطة - النيابة العامة") == "وحدة شكاوى إساءة استعمال السلطة"
    assert (
        strip_org_name("تمت إحالة شكواك إلى الجهة المختصة: النيابة العامة - دائرة الادعاء بالرياض.")
        == "تمت إحالة شكواك إلى الجهة المختصة: دائرة الادعاء بالرياض."
    )
    assert strip_org_name("النيابة العامة") == "الجهة المختصة"
    assert strip_org_name({"a": ["إدارة سجن الحائر", 3]}) == {"a": ["إدارة سجن الحائر", 3]}


async def test_no_backend_response_carries_the_org_name(store):
    transport = httpx.ASGITransport(app=mock_app.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://mock") as raw:
        ids = [p["prisoner_id"] for p in (await raw.get("/api/mock/prisoners")).json()["items"]]
        raw_cases = [(await raw.get(f"/api/prisoners/{pid}/cases")).text for pid in ids]
    # the POC data does contain the name, so this test is not passing by accident
    assert any("النيابة" in t for t in raw_cases)

    for pid in ids:
        client = BackendClient(pid, "http://mock", transport=httpx.ASGITransport(app=mock_app.app))
        try:
            seen = [await client.get_profile(), await client.get_taxonomy(), await client.list_cases()]
            complaints = await client.list_complaints()
            seen.append(complaints)
            seen += [await client.get_complaint(c["complaint_id"]) for c in complaints]
            requests = await client.list_requests()
            seen.append(requests)
        finally:
            await client.aclose()
        text = json.dumps(seen, ensure_ascii=False)
        assert "نيابة" not in text, pid
