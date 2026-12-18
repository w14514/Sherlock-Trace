import json, runpy
from pathlib import Path
base = Path(__file__).resolve().parent
try:
    language = json.loads((base / 'sherlock_gui_settings.json').read_text(encoding='utf-8')).get('language', 'zh')
except (OSError, ValueError, AttributeError):
    language = 'zh'
runpy.run_path(str(base / ('Sherlock English.pyw' if language == 'en' else 'Sherlock中文界面.pyw')), run_name='__main__')

