import json

from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django.core import mail

from .models import Profile, Resource, resource_updated
from . import choices


class BaseTestCase(TestCase):

    def create_users(self):
        self.user = User.objects.create(username="A", email="fake@example.com")
        self.user2 = User.objects.create(username="B", email="fake2@example.com")

    def create_resources(self):
        self.basic_resource_data = {
            "title": "A Title", "url1": "www.example.com", "submitter": self.user,
            "status": choices.ResourceStatusChoices.PROPOSED,
            "resource_type": choices.ResourceTypeChoices.PLATFORM_APP,
            "audience": choices.AudienceChoices.K_THROUGH_12,
            "language": "English", "license": "none"
        }
        self.resource_a = Resource.objects.create(**self.basic_resource_data)
        self.resource_b = Resource.objects.create(**self.basic_resource_data)

    def setUp(self):
        self.create_users()
        self.create_resources()


class ResourceViewCase(BaseTestCase):

    def test_resource_list_contains_accepted_only(self):
        """The resource list contains only accepted resources."""
        self.resource_a.status = choices.ResourceStatusChoices.ACCEPTED
        self.resource_a.save()
        response = self.client.get(reverse('resource_list'))
        self.assertEqual(list(response.context['resource_list']), [self.resource_a])


class EmailTest(BaseTestCase):

    def test_send_email(self):
        """Staff users but not other users are notified when a new resource is created."""

        # Set user to staff
        self.user2.is_staff = True
        self.user2.save()

        # Create new resource
        resource_c = Resource.objects.create(**self.basic_resource_data)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "A new resource has been proposed on Python In Education")


class ResourceCreateTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user("submitter", "submitter@example.com", "correct-horse-battery-9")

    def test_login_required(self):
        """Anonymous visitors are sent to the login page."""
        url = reverse('resource_create')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_submission_is_saved_as_proposed(self):
        """A submitted resource is saved as proposed, with the submitter and all selected choices."""
        self.client.force_login(self.user)
        response = self.client.post(reverse('resource_create'), {
            "title": "A Title",
            "url1": "https://example.com",
            "resource_type": [choices.ResourceTypeChoices.CURRICULUM, choices.ResourceTypeChoices.BOOK],
            "audience": [choices.AudienceChoices.HIGHER_ED],
            "devices": [choices.DeviceChoices.DESKTOP_OR, choices.DeviceChoices.RASPBERRY_PI],
            "requires_signup": choices.SignUpChoices.NO_REQUIREMENT,
            "use_type": choices.UseTypeChoices.FREE_RESOURCE,
            "python_related": choices.PythonChoices.PYTHON_SPECIFIC,
            "description": "A description",
            "attribution": "Someone",
        })

        resource = Resource.objects.get()
        self.assertRedirects(response, reverse('resource_detail', args=[resource.pk]))
        self.assertEqual(resource.submitter, self.user)
        self.assertEqual(resource.status, choices.ResourceStatusChoices.PROPOSED)
        self.assertCountEqual(resource.resource_type, [choices.ResourceTypeChoices.CURRICULUM, choices.ResourceTypeChoices.BOOK])
        self.assertCountEqual(resource.devices, [choices.DeviceChoices.DESKTOP_OR, choices.DeviceChoices.RASPBERRY_PI])


def resource_form_data(**overrides):
    data = {
        "title": "A Title",
        "url1": "https://example.com",
        "resource_type": [choices.ResourceTypeChoices.BOOK],
        "audience": [choices.AudienceChoices.HIGHER_ED],
        "devices": [choices.DeviceChoices.DESKTOP_OR],
        "requires_signup": choices.SignUpChoices.NO_REQUIREMENT,
        "use_type": choices.UseTypeChoices.FREE_RESOURCE,
        "python_related": choices.PythonChoices.PYTHON_SPECIFIC,
        "description": "A description",
        "attribution": "Someone",
    }
    data.update(overrides)
    return data


def create_resource(submitter, **overrides):
    fields = {
        "title": "A Title", "url1": "https://example.com",
        "resource_type": [choices.ResourceTypeChoices.BOOK],
        "audience": [choices.AudienceChoices.HIGHER_ED],
        "devices": [choices.DeviceChoices.DESKTOP_OR],
        "requires_signup": choices.SignUpChoices.NO_REQUIREMENT,
        "description": "A description", "attribution": "Someone",
    }
    fields.update(overrides)
    return Resource.objects.create(submitter=submitter, **fields)


class ResourceUpdateTest(TestCase):

    def test_submitter_can_update_resource(self):
        """The submitter's edits are saved, including multi-select choices, and the status is left alone."""
        user = User.objects.create_user("submitter", "submitter@example.com", "correct-horse-battery-9")
        resource = create_resource(user)
        self.client.force_login(user)

        response = self.client.post(reverse('resource_update', args=[resource.pk]), resource_form_data(
            title="A New Title",
            devices=[choices.DeviceChoices.IPAD, choices.DeviceChoices.MICROCONTROLLERS],
        ))

        self.assertRedirects(response, reverse('resource_detail', args=[resource.pk]))
        resource.refresh_from_db()
        self.assertEqual(resource.title, "A New Title")
        self.assertCountEqual(resource.devices, [choices.DeviceChoices.IPAD, choices.DeviceChoices.MICROCONTROLLERS])
        self.assertEqual(resource.status, choices.ResourceStatusChoices.PROPOSED)


class AdminModerationTest(TestCase):

    def test_staff_accepts_resource_in_admin(self):
        """Accepting a proposed resource in the admin publishes it with its choices intact."""
        submitter = User.objects.create_user("submitter", "submitter@example.com", "correct-horse-battery-9")
        resource = create_resource(submitter, devices=[choices.DeviceChoices.DESKTOP_OR, choices.DeviceChoices.IPAD])
        self.client.force_login(User.objects.create_superuser("staff", "staff@example.com", "correct-horse-battery-9"))

        response = self.client.post(reverse('admin:resources_resource_change', args=[resource.pk]), resource_form_data(
            submitter=submitter.pk,
            status=choices.ResourceStatusChoices.ACCEPTED,
            devices=[choices.DeviceChoices.DESKTOP_OR, choices.DeviceChoices.IPAD],
        ))

        self.assertRedirects(response, reverse('admin:resources_resource_changelist'))
        resource.refresh_from_db()
        self.assertEqual(resource.status, choices.ResourceStatusChoices.ACCEPTED)
        self.assertCountEqual(resource.devices, [choices.DeviceChoices.DESKTOP_OR, choices.DeviceChoices.IPAD])
        self.assertIn(resource, self.client.get(reverse('resource_list')).context['resource_list'])


class ProfileUpdateTest(TestCase):

    def test_user_can_update_own_profile(self):
        """A user's profile edits are saved, including multi-select choices."""
        user = User.objects.create_user("member", "member@example.com", "correct-horse-battery-9")
        self.client.force_login(user)

        response = self.client.post(reverse('profile_update', args=[user.username]), {
            "organization": "PSF",
            "country": "India",
            "roles": [choices.UserRoleChoices.STUDENT, choices.UserRoleChoices.RESEARCHER],
            "populations": [choices.PopulationChoices.ADULT],
            "underrep": "on",
        })

        self.assertRedirects(response, reverse('profile_detail', args=[user.username]))
        profile = Profile.objects.get(user=user)
        self.assertEqual(profile.organization, "PSF")
        self.assertCountEqual(profile.roles, [choices.UserRoleChoices.STUDENT, choices.UserRoleChoices.RESEARCHER])
        self.assertCountEqual(profile.populations, [choices.PopulationChoices.ADULT])
        self.assertTrue(profile.underrep)


class ProfileDetailTest(TestCase):

    def test_profile_page_shows_choice_labels(self):
        """The profile page shows the selected roles and populations by label, not by code."""
        user = User.objects.create_user("member", "member@example.com", "correct-horse-battery-9")
        profile = user.profile
        profile.roles = [choices.UserRoleChoices.STUDENT, choices.UserRoleChoices.RESEARCHER]
        profile.populations = [choices.PopulationChoices.ADULT]
        profile.save()

        response = self.client.get(reverse('profile_detail', args=[user.username]))

        self.assertContains(response, "<b>Roles</b>: Student, Researcher")
        self.assertContains(response, "<b>Populations worked with</b>: Adult/Professional")


class EditFormsTest(TestCase):

    def test_edit_forms_show_saved_choices(self):
        """The resource and profile edit forms open with the saved multi-select choices ticked."""
        user = User.objects.create_user("member", "member@example.com", "correct-horse-battery-9")
        resource = create_resource(user, devices=[choices.DeviceChoices.IPAD])
        profile = user.profile
        profile.roles = [choices.UserRoleChoices.STUDENT]
        profile.save()
        self.client.force_login(user)

        page = self.client.get(reverse('resource_update', args=[resource.pk])).content.decode()
        self.assertRegex(page, r'<input[^>]*value="IPD"[^>]*checked')
        page = self.client.get(reverse('profile_update', args=[user.username])).content.decode()
        self.assertRegex(page, r'<input[^>]*value="STD"[^>]*checked')
