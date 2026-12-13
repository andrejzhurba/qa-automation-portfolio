# Validation results

The latest combined run of API, SQL, Selenium, and Playwright in GitHub Actions succeeded: **43 tests, no failures, errors, or skips**. [Run](https://github.com/andrejzhurba/qa-automation-portfolio/actions/runs/48410390327). The JUnit report and four UI screenshots are in the `test-results` artifact.

The three Playwright scenarios check FIFO and repeated call ending, an invalid number, and state preservation after an agent ID conflict. The first CI run revealed an extra field in the expected response structure: the test did not account for the `last_routed` field. The check was changed to compare the full state before and after the rejected operation; the combined rerun passed.

After the payment SQL audit was added, a combined run was performed:

```text
python3 -m pytest --junitxml=reports/api-and-sql.xml
39 passed in 13.44s
```

26 telephony API checks and 13 SQL audit checks passed with no failures or skips. The SQL tests use artificial staging data and do not connect to banking systems.

Verified on December 9, 2026 after splitting the UI into HTML, JavaScript, and CSS.

## Automated checks

Environment: Python 3.13.13, pytest 9.0.3, requests 2.34.1.

```text
python3 -m pytest --junitxml=reports/api.xml
26 passed in 13.27s
```

26 checks executed; no errors, failures, or skips. Report: `reports/api.xml`.

Import checks and Python formatting were done with Ruff. The final `ruff check qa_portfolio tests` passed with no findings. The syntax check `node --check qa_portfolio/static/app.js` passed.

## UI verification

In the browser the following scenario passed: add an agent → create the first call → create the second call → answer the first → end the first. The second call was assigned to the released agent. After the file structure change the page was reloaded; answering the second call moved it to active.

State snapshot after the rerun: `reports/ui-verified.jpg`.

## Selenium

`tests/ui/test_call_lifecycle.py` checks adding an agent, an incoming call, answering, ending, and UI-to-API reconciliation. The test ran in GitHub Actions with Chrome on Ubuntu.

The combined API, SQL, and Selenium run succeeded: **40 tests, 0 failures, 0 errors, 0 skipped**. Pytest time — 26.516 seconds. [Run of December 9, 2026](https://github.com/andrejzhurba/qa-automation-portfolio/actions/runs/48407196941).

The JUnit report and the UI screenshot `selenium-ui.png` are saved in the `test-results` artifact of that run.

Selenium run instructions are in the README. It requires installed dependencies and Chrome/Chromium with a suitable driver.
