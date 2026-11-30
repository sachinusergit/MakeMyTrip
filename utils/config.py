import json, os, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def load_config():
    with open(ROOT / 'config' / 'config.yaml', 'r', encoding='utf-8') as f:
        cfg = yaml.safe_load(f)
    cfg['platform'] = os.getenv('PLATFORM', cfg.get('platform', 'android')).lower()
    cfg['appium_server_url'] = os.getenv('APPIUM_URL', cfg.get('appium_server_url', 'http://127.0.0.1:4723'))
    return cfg

def load_caps(platform):
    p = ROOT / 'config' / f'{platform}_caps.json'
    with open(p, 'r', encoding='utf-8') as f:
        caps = json.load(f)
    udid = os.getenv('MMT_DEVICE_UDID')
    if udid and platform == 'android':
        caps['appium:udid'] = udid
    return caps
