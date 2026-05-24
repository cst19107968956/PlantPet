"""
PlantPet desktop entry.

Boot order:
  1. Parse CLI args (--base-url, --no-launch, ...)
  2. Ensure Flask backend is running (attach or spawn)
  3. Fetch initial state and create the PetWindow
  4. Create QuickChatBubble and ChatDialog
  5. Subscribe to /api/state/events; window auto-updates
  6. On exit, stop SSE thread + kill spawned Flask
"""
import argparse
import logging
import os
import sys
from urllib import request as urllib_request
from urllib.error import URLError
from urllib.parse import urlparse, urlunparse

from PySide6.QtWidgets import QApplication, QMessageBox

# Make 'pet_app' package importable when launched directly
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import settings_loader as cfg
from pet_app.flask_launcher import FlaskLauncher
from pet_app.state_client import StateClient
from pet_app.pet_window import PetWindow
from pet_app.tray import PetTray
from pet_app.quick_chat_bubble import QuickChatBubble
from pet_app.chat_dialog import ChatDialog

# Locate src/web/ (which holds Flask app.py + config.py) under both dev
# and PyInstaller-frozen layouts. PlantPet.spec bundles src/web as 'web/'.
if getattr(sys, 'frozen', False):
    DEFAULT_WEB_DIR = os.path.join(sys._MEIPASS, 'web')
else:
    DEFAULT_WEB_DIR = os.path.normpath(os.path.join(_HERE, '..', 'web'))

COMMON_BACKEND_PORTS = (5010, 5001, 5000)
DEFAULT_BASE_URL = 'http://localhost:5010'


def _normalize_base_url(url: str | None) -> str | None:
    if not url:
        return None
    text = str(url).strip()
    if not text:
        return None
    if '://' not in text:
        text = 'http://' + text
    return text.rstrip('/')


def _base_url_for_port(seed_url: str | None, port: int) -> str:
    parsed = urlparse(_normalize_base_url(seed_url) or DEFAULT_BASE_URL)
    host = parsed.hostname or 'localhost'
    if host in ('0.0.0.0', '::'):
        host = 'localhost'
    netloc = f'[{host}]' if ':' in host and not host.startswith('[') else host
    netloc = f'{netloc}:{port}'
    return urlunparse((parsed.scheme or 'http', netloc, '', '', '', '')).rstrip('/')


def _dedupe(items):
    seen = set()
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        yield item


def _desktop_api_ready(base_url: str, timeout: float = 0.8) -> bool:
    try:
        req = urllib_request.Request(f"{base_url}/api/state")
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (URLError, TimeoutError, OSError):
        return False


def resolve_base_url(configured_url: str | None) -> tuple[str, str]:
    env_url = _normalize_base_url(os.environ.get('PLANT_PET_BASE_URL'))
    preferred = env_url or _normalize_base_url(configured_url) or DEFAULT_BASE_URL
    candidates = [env_url, _normalize_base_url(configured_url)]
    candidates.extend(_base_url_for_port(preferred, port) for port in COMMON_BACKEND_PORTS)

    for candidate in _dedupe(candidates):
        if _desktop_api_ready(candidate):
            source = 'configured' if candidate == preferred else 'discovered'
            return candidate, source
    return preferred, 'configured'


def configure_logging():
    log_dir = os.path.join(
        os.environ.get('APPDATA') or os.path.expanduser('~/.config'),
        'PlantPet', 'logs',
    )
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, 'desktop.log')
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        handlers=[
            logging.FileHandler(log_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main():
    parser = argparse.ArgumentParser(description='PlantPet desktop')
    parser.add_argument('--base-url', default=None,
                        help='Flask backend URL; omitted means auto-detect desktop_api')
    parser.add_argument('--web-backend-dir', default=DEFAULT_WEB_DIR,
                        help='Path to Flask app dir (src/web in dev, _MEIPASS/web when frozen)')
    parser.add_argument('--no-launch', action='store_true',
                        help='Do not spawn Flask, attach only')
    args = parser.parse_args()

    configure_logging()
    log = logging.getLogger('main')

    configured_base_url = args.base_url or cfg.get('base_url', DEFAULT_BASE_URL)
    if args.base_url:
        base_url = _normalize_base_url(args.base_url) or DEFAULT_BASE_URL
        base_url_source = 'cli'
    else:
        base_url, base_url_source = resolve_base_url(configured_base_url)
    if base_url != _normalize_base_url(configured_base_url):
        log.info(f"using {base_url} ({base_url_source}; configured {configured_base_url})")
    else:
        log.info(f"using {base_url} ({base_url_source})")

    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)  # window is hidden by tray later

    launcher = FlaskLauncher(args.web_backend_dir, base_url=base_url)

    try:
        if args.no_launch:
            if not launcher.is_reachable():
                QMessageBox.critical(None, 'PlantPet',
                                     f'Flask backend desktop_api not reachable at {base_url}')
                return 1
            log.info(f"--no-launch: attached to existing Flask at {base_url}")
        else:
            mode = launcher.ensure_running()
            log.info(f"Flask {mode} at {base_url}")
    except Exception as e:
        log.exception("failed to start Flask")
        QMessageBox.critical(None, 'PlantPet', f'Failed to start Flask:\n{e}')
        return 1

    client = StateClient(base_url)
    window = PetWindow(base_url=base_url)

    # Create chat components
    quick_chat = QuickChatBubble(window, base_url=base_url)
    chat_dialog = ChatDialog(base_url=base_url)
    window.set_chat_components(quick_chat, chat_dialog)

    tray = PetTray(base_url, window, chat_dialog=chat_dialog)

    # initial state
    initial = client.fetch_initial()
    if initial:
        window.apply_state(initial)
        log.info(f"initial state applied: pet={initial.get('petId')} status={initial.get('lastStatus')}")
    else:
        log.info("no initial state; showing default pet")

    # subscribe to live updates
    def on_state_updated(pet_data: dict):
        window.apply_state(pet_data)
        chat_dialog.apply_state(pet_data)
    client.state_updated.connect(on_state_updated)
    client.start_subscribe()

    tray.show()
    window.show()

    def cleanup():
        log.info("shutting down")
        client.stop()
        tray.hide()
        launcher.stop()

    qt_app.aboutToQuit.connect(cleanup)
    return qt_app.exec()


if __name__ == '__main__':
    sys.exit(main())
