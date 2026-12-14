import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from resources import choices
from resources.models import Resource


PASSWORD = "correct-horse-battery-9"


class SignUpTest(TestCase):

    def test_activation_mail_activates_account(self):
        """Signing up creates an inactive account and mails a link to a form that activates it."""
        response = self.client.post(reverse('django_registration_register'), {
            "username": "newcomer",
            "email": "newcomer@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse('django_registration_complete'))
        self.assertFalse(User.objects.get(username="newcomer").is_active)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["newcomer@example.com"])
        activation_url = re.search(r"/accounts/activate/\?activation_key=\S+", mail.outbox[0].body).group()
        client = Client(enforce_csrf_checks=True)
        page = client.get(activation_url).content.decode()
        activation_key = re.search(r'name="activation_key" value="([^"]+)"', page).group(1)
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
        response = client.post(
            reverse('django_registration_activate'),
            {"activation_key": activation_key, "csrfmiddlewaretoken": token})
        self.assertRedirects(response, reverse('django_registration_activation_complete'))
        self.assertTrue(User.objects.get(username="newcomer").is_active)


class LoginTest(TestCase):

    def test_login_with_username_or_email(self):
        """Both login backends work: by username and by email address."""
        user = User.objects.create_user("member", "member@example.com", PASSWORD)
        for identifier in ("member", "member@example.com"):
            with self.subTest(identifier=identifier):
                response = self.client.post(reverse('login'), {"username": identifier, "password": PASSWORD})
                self.assertRedirects(response, reverse('index'))
                self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
                self.client.logout()


class PasswordResetTest(TestCase):

    def test_reset_mail_link_sets_new_password(self):
        """Requesting a reset mails a link that lets the user set a new password."""
        User.objects.create_user("member", "member@example.com", PASSWORD)
        new_password = "staple-battery-horse-7"

        response = self.client.post(reverse('password_reset'), {"email": "member@example.com"})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["member@example.com"])

        reset_path = re.search(r"/accounts/reset/[^/\s]+/[^/\s]+/", mail.outbox[0].body).group()
        set_password_url = self.client.get(reset_path, follow=True).redirect_chain[-1][0]
        response = self.client.post(set_password_url, {"new_password1": new_password, "new_password2": new_password})
        self.assertRedirects(response, reverse('password_reset_complete'))
        self.assertTrue(self.client.login(username="member", password=new_password))


class SignOutTest(TestCase):

    def test_navbar_sign_out_button_logs_out(self):
        """Submitting the navbar's Sign Out form the way a browser does ends the session."""
        client = Client(enforce_csrf_checks=True)
        client.force_login(User.objects.create_user("member", "member@example.com", PASSWORD))
        page = client.get(reverse('index')).content.decode()
        action, form = re.search(
            r'<form[^>]*\baction="([^"]+)"[^>]*>((?:(?!</form>).)*Sign Out)', page, re.S).groups()
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', form).group(1)

        response = client.post(action, {"csrfmiddlewaretoken": token})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", client.session)


class PublicPagesTest(TestCase):

    def test_public_pages_load(self):
        """Every public page renders, including ones that show a resource and a profile."""
        user = User.objects.create_user("member", "member@example.com", PASSWORD)
        resource = Resource.objects.create(
            title="A Title", url1="https://example.com", submitter=user,
            status=choices.ResourceStatusChoices.ACCEPTED,
            resource_type=[choices.ResourceTypeChoices.BOOK],
            audience=[choices.AudienceChoices.HIGHER_ED],
            devices=[choices.DeviceChoices.DESKTOP_OR],
            requires_signup=choices.SignUpChoices.NO_REQUIREMENT,
            description="A description", attribution="Someone",
        )
        urls = [
            reverse('index'),
            reverse('getting_started'),
            reverse('connect'),
            reverse('code_of_conduct'),
            reverse('resource_list'),
            reverse('resource_detail', args=[resource.pk]),
            reverse('profile_detail', args=[user.username]),
            reverse('login'),
            reverse('django_registration_register'),
            reverse('admin:login'),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class HealthCheckTest(SimpleTestCase):

    @override_settings(ALLOWED_HOSTS=["education.python.org"], SECURE_SSL_REDIRECT=True)
    def test_answers_probe_from_unlisted_host_over_http(self):
        """A probe with the pod IP as Host and no X-Forwarded-Proto still gets 200."""
        response = self.client.get("/_health/", HTTP_HOST="10.0.0.1:8000")
        self.assertEqual(response.status_code, 200)
