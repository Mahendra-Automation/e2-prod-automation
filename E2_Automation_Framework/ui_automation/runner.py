from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    'dashboard_regions': 'Dashboard and region enablement',
    'buckets': 'Bucket management',
    'objects': 'Object upload, retrieval, copy/move and delete',
    'users': 'User management and bucket permissions',
    'activity_logs': 'Activity logs and PDF export',
    'access_keys': 'Access key management',
    'security_2fa': 'Security and two-factor authentication',
    'profile': 'Account profile and email changes',
    'billing': 'Billing, invoices and payment settings',
    'preferences': 'Storage, egress and renewal notifications',
    'replication': 'Object replication jobs',
    'event_notifications': 'Bucket event notifications',
    'cloud_migration': 'Cloud data migration',
    'sso': 'Single sign-on',
    'account_management': 'Account management',
    'third_party_apps': 'Third-party S3 compatible applications',
    'pricing': 'Pricing information',
    'reseller': 'Reseller information',
    'e2_mcp': 'IDrive e2 MCP',
    'security_token_service': 'Security Token Service',
}

def run_ui(selection=None):
    requested = [item.strip() for item in selection.split(',')] if selection else list(MODULES)
    unknown = sorted(set(requested) - set(MODULES))
    if unknown:
        raise ValueError(f'Unknown UI module(s): {", ".join(unknown)}. Valid: {", ".join(MODULES)}')
    reports = ROOT / 'reports' / 'ui'
    reports.mkdir(parents=True, exist_ok=True)
    expression = ' or '.join(requested)
    test_file = ROOT / 'ui_automation' / 'test_cases' / 'test_faq_modules.py'
    return subprocess.run([sys.executable, '-m', 'pytest', '-v', '-k', expression,
        '--junitxml=' + str(reports / 'results.xml'), str(test_file)], cwd=ROOT).returncode
