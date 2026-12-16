"""The admin pages actually render.

A fieldset naming a non-editable field is a hard FieldError raised at form
construction, so it never shows up in a check or a migration -- only as a 500
the first time someone opens the page. These tests open all of them.
"""

from django.contrib import admin
from django.test import RequestFactory, TestCase

from authentication.models import User
from authentication.tests.factories import PASSWORD, make_user

ADMIN_PASSWORD = PASSWORD


class AdminPagesRenderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_superuser(
            username='admin_smoke', email='admin_smoke@example.com',
            password=ADMIN_PASSWORD, first_name='Admin', last_name='Smoke',
        )

    def setUp(self):
        self.client.force_login(self.staff)

    def test_every_registered_model_lists_and_adds(self):
        # simplejwt's OutstandingTokenAdmin refuses `add` on purpose -- tokens
        # are minted by the API, never typed in -- so a 403 there is correct
        # and only the pages an admin actually offers are checked.
        request = RequestFactory().get('/admin/')
        request.user = self.staff

        for model, model_admin in admin.site._registry.items():
            label = f'{model._meta.app_label}/{model._meta.model_name}'
            pages = [('changelist', f'/admin/{label}/')]
            if model_admin.has_add_permission(request):
                pages.append(('add', f'/admin/{label}/add/'))

            for page, url in pages:
                with self.subTest(model=label, page=page):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_the_user_change_page_renders(self):
        """Regression: `date_joined` is redefined on this model as
        auto_now_add, which makes it non-editable, while UserAdmin's inherited
        "Important dates" fieldset still names it."""
        user = make_user('alicew', 'patient')
        response = self.client.get(f'/admin/authentication/user/{user.pk}/change/')
        self.assertEqual(response.status_code, 200)

    def test_date_joined_is_shown_but_not_editable(self):
        user = make_user('alicew', 'patient')
        response = self.client.get(f'/admin/authentication/user/{user.pk}/change/')
        body = response.content.decode()

        self.assertIn('Date joined', body)
        # Read-only fields are rendered as text, never as a form input.
        self.assertNotIn('name="date_joined"', body)

    def test_a_user_can_still_be_edited(self):
        """Marking the timestamps read-only must not break saving the rest."""
        user = make_user('alicew', 'patient')
        response = self.client.post(
            f'/admin/authentication/user/{user.pk}/change/',
            {
                'username': 'alicew', 'email': 'alicew@example.com',
                'first_name': 'Alice', 'last_name': 'Williams',
                'role': 'patient', 'phone': '', 'address': '',
                'is_active': 'on',
                '_save': 'Save',  # the submit button the change view looks for
            },
        )
        # A save that validates redirects; a 200 means the form came back with
        # errors, so surface them rather than just the status code.
        self.assertEqual(response.status_code, 302,
                         getattr(response, 'context', None)
                         and response.context['adminform'].form.errors)
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Alice')
