from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright


@pytest.fixture
def page(live_server, request):
    base, _ = live_server
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            base_url=base, viewport={"width": 1280, "height": 900}
        )
        page = context.new_page()
        page.goto("/")
        try:
            yield page
        finally:
            Path("reports").mkdir(exist_ok=True)
            try:
                page.screenshot(path=f"reports/{request.node.name}.png")
            finally:
                context.close()
                browser.close()


def test_fifo_assignment_and_repeated_end_preserve_busy_agent(page):
    page.get_by_role("button", name="Add agent", exact=True).click()
    expect(page.locator("#agents")).to_have_text("agent-a: available")

    page.get_by_label("Caller", exact=True).fill("+12025550101")
    page.get_by_role("button", name="Simulate incoming call", exact=True).click()
    first = page.get_by_role("row").filter(has_text="+12025550101")
    expect(first).to_have_attribute("data-status", "ringing")
    first.get_by_role("button", name="Answer", exact=True).click()
    expect(first).to_have_attribute("data-status", "active")

    page.get_by_label("Caller", exact=True).fill("+12025550102")
    page.get_by_role("button", name="Simulate incoming call", exact=True).click()
    second = page.get_by_role("row").filter(has_text="+12025550102")
    expect(second).to_have_attribute("data-status", "queued")
    first_id = first.get_attribute("data-call-id")
    first.get_by_role("button", name="End", exact=True).click()
    expect(first).to_have_attribute("data-status", "ended")
    expect(second).to_have_attribute("data-status", "ringing")

    response = page.request.post(f"/api/calls/{first_id}/end", data={})
    assert response.status == 200
    page.reload()
    expect(second).to_have_attribute("data-status", "ringing")
    expect(page.locator("#agents")).to_have_text("agent-a: busy")
    state = page.request.get("/api/state").json()
    assert [call["status"] for call in state["calls"]] == ["ended", "ringing"]


def test_invalid_caller_shows_error_without_creating_call(page):
    page.get_by_label("Caller", exact=True).fill("not-a-number")
    with page.expect_response("**/api/calls") as response:
        page.get_by_role("button", name="Simulate incoming call", exact=True).click()
    assert response.value.status == 400
    expect(page.get_by_role("status")).to_have_text(
        "Caller must contain 7–15 digits with an optional leading +"
    )
    expect(page.locator("#calls tbody tr")).to_have_count(0)
    assert page.request.get("/api/state").json()["calls"] == []
    expect(
        page.get_by_role("button", name="Simulate incoming call", exact=True)
    ).to_be_enabled()


def test_duplicate_agent_reports_conflict_and_keeps_original(page):
    add_agent = page.get_by_role("button", name="Add agent", exact=True)
    add_agent.click()
    expect(page.locator("#agents")).to_have_text("agent-a: available")
    original_state = page.request.get("/api/state").json()
    with page.expect_response("**/api/agents") as response:
        add_agent.click()
    assert response.value.status == 409
    expect(page.get_by_role("status")).to_have_text("Agent already exists")
    expect(page.locator("#agents .agent")).to_have_count(1)
    assert page.request.get("/api/state").json() == original_state
    expect(add_agent).to_be_enabled()
