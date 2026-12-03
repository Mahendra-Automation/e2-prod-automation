import json
import pytest
from ui_automation.runner import MODULES, ROOT
from ui_automation.browser import run_steps

@pytest.mark.parametrize('module', list(MODULES), ids=list(MODULES))
def test_configured_faq_ui_module(module):
    data_path = ROOT / 'test_data' / 'ui' / 'ui_test_data.json'
    selectors_path = ROOT / 'ui_automation' / 'config' / 'selectors.json'
    data = json.loads(data_path.read_text(encoding='utf-8'))
    selectors = json.loads(selectors_path.read_text(encoding='utf-8'))
    module_data = data.get('modules', {}).get(module, {})
    if not module_data.get('steps'):
        pytest.skip(f'Add user-provided steps for {module} in test_data/ui/ui_test_data.json')
    if not module_data.get('base_url'):
        pytest.skip(f'Add user-provided base_url for {module} in test_data/ui/ui_test_data.json')
    run_steps(module_data['base_url'], module_data['steps'], selectors)
