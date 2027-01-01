import hashlib

from django.contrib.auth import get_user_model

User = get_user_model()

import requests
from django.conf import settings

class MoodleAccountAuthorization:
    def authenticate(self, _, **kwargs):
        username = kwargs.get('username')
        password = kwargs.get('password')

        if not all([username, password]):
            return None

        # POST keeps the password out of the URL, which web servers write to their access logs.
        r = requests.post(settings.MOODLE_URL, data={
            'username': username,
            'password': password,
            'service': 'moodle_mobile_app',
        }, timeout=10)

        # The response holds a Moodle access token: never print or log it.
        if "token" not in r.json():
            return None

        try:
            user = User.objects \
                .prefetch_related('roles') \
                .filter(username=username).get()
        except User.DoesNotExist:
            return None

        if not user.is_staff:
            return None
        return user

    def get_user(self, user_id):
        try:
            return User.objects.prefetch_related('roles').get(pk=user_id)
        except User.DoesNotExist:
            return None
