"""
FlaskLauncher - in-process Werkzeug server hosting web_backend's Flask app.

Why in-process instead of subprocess:
  After PyInstaller freezes the app, sys.executable is the desktop exe, not a
  Python interpreter, so `Popen([sys.executable, 'app.py'])` would silently
  recurse into the desktop pet again. Hosting Flask in a daemon thread keeps
  the model viable both in source-checkout dev runs and after packaging.

Behavior:
  - If a Flask with desktop_api is already responding at base_url, attach.
  - Otherwise, import web_backend's `app` object and spin Werkzeug in a thread.
  - On shutdown, only stop the server if WE started it.
"""
import importlib.util
import logging
import os
import sys
import threading
import time
from urllib import request as urllib_request
from urllib.error import URLError
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class FlaskLauncher:
    def __init__(
        self,
        web_backend_dir: str,
        base_url: str = 'http://localhost:5010',
        startup_timeout: float = 15.0,
    ):
        self.web_backend_dir = os.path.abspath(web_backend_dir)
        self.base_url = base_url.rstrip('/')
        self.startup_timeout = startup_timeout
        self._server = None
        self._thread: threading.Thread | None = None
        self._we_started_it = False

    def _endpoint_ok(self, path: str, timeout: float = 1.5) -> bool:
        try:
            req = urllib_request.Request(f"{self.base_url}{path}")
            with urllib_request.urlopen(req, timeout=timeout) as resp:
                return resp.status == 200
        except (URLError, TimeoutError, OSError):
            return False

    def has_desktop_api(self, timeout: float = 1.5) -> bool:
        return self._endpoint_ok('/api/state', timeout=timeout)

    def is_reachable(self, timeout: float = 1.5) -> bool:
        return self.has_desktop_api(timeout=timeout)

    def ensure_running(self) -> str:
        """Returns 'attached' or 'spawned'."""
        if self.is_reachable():
            logger.info(f"[FlaskLauncher] attached to existing Flask at {self.base_url}")
            return 'attached'

        app_py = os.path.join(self.web_backend_dir, 'app.py')
        if not os.path.exists(app_py):
            raise FileNotFoundError(f"web_backend app.py not found: {app_py}")

        # Make web_backend importable for its internal `from config import ...`
        # and `from agents.xxx import ...` statements.
        if self.web_backend_dir not in sys.path:
            sys.path.insert(0, self.web_backend_dir)

        # IMPORTANT: cannot use `from app import app` here because our own
        # PySide6 package is also called `app`. Load web_backend's app.py by
        # file path under a unique module name to sidestep the name collision.
        original_cwd = os.getcwd()
        try:
            os.chdir(self.web_backend_dir)
            app_module = self._load_module_by_path('web_app_module', app_py)
            flask_app = app_module.app
            config_module = self._load_module_by_path(
                'web_config_module',
                os.path.join(self.web_backend_dir, 'config.py'),
            )
            Config = config_module.Config
        finally:
            try:
                os.chdir(original_cwd)
            except OSError:
                pass

        # Ensure upload dir exists (normally created in app.py's __main__ block)
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

        from werkzeug.serving import make_server
        u = urlparse(self.base_url)
        host = u.hostname or '127.0.0.1'
        port = u.port or 5010

        try:
            self._server = make_server(host, port, flask_app, threaded=True)
        except OSError as e:
            raise RuntimeError(
                f"Cannot bind {host}:{port} for Flask (port in use?): {e}"
            ) from e

        self._thread = threading.Thread(
            target=self._server.serve_forever,
            daemon=True,
            name='FlaskServer',
        )
        self._thread.start()
        self._we_started_it = True
        logger.info(f"[FlaskLauncher] in-process Flask started on {host}:{port}")

        deadline = time.time() + self.startup_timeout
        while time.time() < deadline:
            if self.is_reachable():
                return 'spawned'
            time.sleep(0.2)

        self.stop()
        raise TimeoutError(f"Flask did not become ready within {self.startup_timeout}s")

    @staticmethod
    def _load_module_by_path(module_name: str, file_path: str):
        """Load a Python file as a uniquely-named module, bypassing sys.path lookup."""
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"could not load {file_path}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = mod
        spec.loader.exec_module(mod)
        return mod

    def stop(self):
        if not self._we_started_it or self._server is None:
            return
        logger.info("[FlaskLauncher] shutting down Werkzeug server")
        try:
            self._server.shutdown()
        except Exception as e:
            logger.warning(f"[FlaskLauncher] shutdown error: {e}")
        if self._thread is not None:
            self._thread.join(timeout=3)
        self._server = None
        self._thread = None
        self._we_started_it = False
