from pathlib import Path

import pytest
import requests


@pytest.fixture
def driver():
    selenium = pytest.importorskip("selenium.webdriver")
    options = selenium.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    browser = selenium.Chrome(options=options)
    try:
        yield browser
    finally:
        Path("reports").mkdir(exist_ok=True)
        try:
            browser.save_screenshot("reports/selenium-ui.png")
        finally:
            browser.quit()


def test_agent_answers_and_ends_call_through_ui(driver, live_server):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as ec
    from selenium.webdriver.support.ui import WebDriverWait

    base, _ = live_server
    wait = WebDriverWait(driver, 10)
    driver.get(base)
    driver.find_element(By.ID, "add-agent").click()
    wait.until(
        ec.text_to_be_present_in_element((By.ID, "agents"), "agent-a: available")
    )
    driver.find_element(By.ID, "enqueue-call").click()
    wait.until(
        ec.presence_of_element_located((By.CSS_SELECTOR, 'tr[data-status="ringing"]'))
    )
    driver.find_element(By.CSS_SELECTOR, 'button[data-action="answer"]').click()
    wait.until(
        ec.presence_of_element_located((By.CSS_SELECTOR, 'tr[data-status="active"]'))
    )
    driver.find_element(By.CSS_SELECTOR, 'button[data-action="end"]').click()
    wait.until(
        ec.presence_of_element_located((By.CSS_SELECTOR, 'tr[data-status="ended"]'))
    )
    wait.until(
        ec.text_to_be_present_in_element((By.ID, "agents"), "agent-a: available")
    )
    state = requests.get(base + "/api/state", timeout=5).json()
    assert len(state["calls"]) == 1
    assert state["calls"][0]["status"] == "ended"
