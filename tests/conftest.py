"""Shared fixtures.

The Alder Falls demo is loaded once per test session (inside the test
database) so tests exercise real guidelines, rules and properties. Each test
runs in a transaction that is rolled back, so changes never leak between tests.
"""

from __future__ import annotations

import io

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image

from coadesk.core.permissions import COMMISSIONER_GROUP, STAFF_GROUP
from coadesk.guidelines.models import WorkType
from coadesk.guidelines.work import ProposedWork
from coadesk.properties.models import Property


@pytest.fixture(scope="session", autouse=True)
def _media_root(tmp_path_factory):
    from django.conf import settings

    settings.MEDIA_ROOT = str(tmp_path_factory.mktemp("media"))
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.COADESK_LLM_URL = ""
    settings.COADESK_BASE_URL = "https://coa.example.test"


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker, _media_root):
    with django_db_blocker.unblock():
        call_command("seed_demo", "--no-users", stdout=io.StringIO())


@pytest.fixture
def staff_user(db):
    user = get_user_model().objects.create_user("pat", "pat@example.test", "pw-for-tests-1", first_name="Pat")
    user.groups.add(Group.objects.get(name=STAFF_GROUP))
    return user


@pytest.fixture
def commissioner(db):
    user = get_user_model().objects.create_user("lee", "lee@example.test", "pw-for-tests-1")
    user.groups.add(Group.objects.get(name=COMMISSIONER_GROUP))
    return user


@pytest.fixture
def staff_client(client, staff_user):
    client.force_login(staff_user)
    return client


@pytest.fixture
def commissioner_client(client, commissioner):
    client.force_login(commissioner)
    return client


@pytest.fixture
def work_type(db):
    def get(slug: str) -> WorkType:
        return WorkType.objects.get(slug=slug)

    return get


@pytest.fixture
def prop(db):
    def get(address: str) -> Property:
        return Property.objects.get(address=address)

    return get


@pytest.fixture
def work(work_type):
    def make(slug: str, action: str, elevation: str = "front", **kwargs) -> ProposedWork:
        return ProposedWork(work_type=work_type(slug), action=action, elevation=elevation, **kwargs)

    return make


@pytest.fixture
def png_upload():
    def make(name: str = "photo.png", size=(32, 24)) -> SimpleUploadedFile:
        buffer = io.BytesIO()
        Image.new("RGB", size, (155, 59, 42)).save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    return make
