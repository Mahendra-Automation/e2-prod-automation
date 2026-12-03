# User supplied UI test steps

Add module-specific test steps here in `ui_test_data.json`. Each module entry requires the real console/page `base_url` and a `steps` array. Supported actions are `goto`, `click`, `fill`, `visible`, `text`, and `screenshot`. For `click`, `fill`, `visible`, and `text`, set `selector` to a key whose actual CSS/text locator you supply in `ui_automation/config/selectors.json`. `fill` steps use a literal `value` or `value_env` to read a secret from local environment variables such as `E2_UI_USERNAME` or `E2_UI_PASSWORD`.

No URL, selector, account identity, password, form input, or expected UI message has been filled in because those values must come from you. A UI module skips until its steps are supplied.
