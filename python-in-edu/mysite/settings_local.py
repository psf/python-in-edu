import os

from django.core.exceptions import ImproperlyConfigured

from .settings import *

# Mail goes to Mailpit over plain SMTP, so never load this next to real mail settings.
if 'EMAIL_HOST' in os.environ:
    raise ImproperlyConfigured("mysite.settings_local is for local development only.")

EMAIL_HOST = 'mailpit'
