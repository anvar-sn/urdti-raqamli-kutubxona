"""Automatic one-time DB migration and seed bootstrap for Vercel Serverless."""

import threading
from django.conf import settings
from django.core.management import call_command
from django.db import connection

_bootstrap_lock = threading.Lock()
_bootstrapped = False


def _ensure_bootstrapped():
    global _bootstrapped
    if _bootstrapped:
        return
    with _bootstrap_lock:
        if _bootstrapped:
            return
        try:
            existing_tables = set(connection.introspection.table_names())
            needs_migrate = 'catalog_user' not in existing_tables or 'django_session' not in existing_tables
            if needs_migrate:
                call_command('migrate', '--noinput', verbosity=0)

            from catalog.models import User, Book, Category
            if (
                User.objects.count() == 0
                or Book.objects.count() == 0
                or not Category.objects.filter(name='Tibbiyot va anatomiya').exists()
                or Book.objects.filter(author='Ziyouz Kutubxonasi').exists()
            ):
                call_command('ensure_library_seed', verbosity=0)

            _bootstrapped = True
        except Exception as exc:
            # Do not permanently lock out retries if DB had a transient cold-start error
            print(f'[AutoBootstrap] Warning: {exc}')


class AutoBootstrapMiddleware:
    """Ensures DB schema and initial library catalog exist on fresh Vercel/cloud deploys."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, 'AUTO_BOOTSTRAP_DB', False):
            path = request.path or ''
            if not (path.startswith('/static/') or path.startswith('/media/') or path == '/favicon.ico'):
                _ensure_bootstrapped()
        return self.get_response(request)
