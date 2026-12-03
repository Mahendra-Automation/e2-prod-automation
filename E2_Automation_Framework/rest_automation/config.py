from pathlib import Path
import json
import yaml

ROOT = Path(__file__).resolve().parents[1]

def load_config():
    config = yaml.safe_load((ROOT / 'config' / 'config.yaml').read_text(encoding='utf-8'))
    credential_path = ROOT / config['credentials_file']
    credentials = json.loads(credential_path.read_text(encoding='utf-8'))
    missing = set(config['endpoints']) - set(credentials)
    if missing:
        raise ValueError('Credentials file needs region keys for: ' + ', '.join(sorted(missing)))
    config['credentials'] = credentials
    environment = ROOT / 'config/rest_environment.local.json'
    config['case_environment'] = json.loads(environment.read_text(encoding='utf-8-sig')) if environment.exists() else {}
    return config

def populated_regions(config):
    return [name for name in config['endpoints']
        if all(isinstance(config['credentials'][name].get(field), str)
               and config['credentials'][name][field].strip() for field in ('accesskey', 'secret key'))]
