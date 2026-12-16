"""Test runner that knows where the domain apps live.

The apps sit in backend/apps/ but are imported by short name ('billing',
'doctors', ...) via the sys.path entry added in settings. Django's default
discovery starts at the project root, where those packages are not importable
under the names their modules use -- so a bare `manage.py test` finds nothing.

This runner points discovery at backend/apps instead, so both of these work:

    python manage.py test                  # everything
    python manage.py test billing          # one app
    python manage.py test billing.tests.test_invoice_numbering
"""

from django.conf import settings
from django.test.runner import DiscoverRunner


class AppsDiscoverRunner(DiscoverRunner):
    @property
    def apps_dir(self):
        return str(settings.BASE_DIR / 'backend' / 'apps')

    def build_suite(self, test_labels=None, **kwargs):
        if self.top_level is None:
            self.top_level = self.apps_dir
        if not test_labels:
            test_labels = [self.apps_dir]
        return super().build_suite(test_labels, **kwargs)
