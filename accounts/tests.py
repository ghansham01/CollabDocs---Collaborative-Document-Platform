from django.contrib.auth import get_user_model
from django.db import IntegrityError
from rest_framework import status
from rest_framework.test import APITestCase
from unittest.mock import patch

User = get_user_model()


class UserApiTests(APITestCase):
    registration_url = "/api/users/"
    profile_url = "/api/users/me/"

    def registration_data(self, **overrides):
        data = {
            "username": "alex",
            "email": "alex@example.com",
            "password": "secure-password-123",
            "first_name": "Alex",
            "last_name": "Example",
        }
        data.update(overrides)
        return data

    def test_registration_hashes_password_and_does_not_return_it(self):
        response = self.client.post(
            self.registration_url,
            self.registration_data(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)
        user = User.objects.get(username="alex")
        self.assertTrue(user.check_password("secure-password-123"))
        self.assertNotEqual(user.password, "secure-password-123")

    def test_registration_rejects_case_insensitive_duplicate_email(self):
        User.objects.create_user(
            username="existing",
            email="alex@example.com",
            password="secure-password-123",
        )

        response = self.client.post(
            self.registration_url,
            self.registration_data(email="ALEX@example.com"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_registration_returns_conflict_for_a_database_race(self):
        with patch(
            "accounts.views.UserRegistrationSerializer.save",
            side_effect=IntegrityError("forced email race"),
        ):
            response = self.client.post(
                self.registration_url,
                self.registration_data(),
                format="json",
            )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_login_and_profile_retrieval_and_update(self):
        user = User.objects.create_user(
            username="alex",
            email="alex@example.com",
            password="secure-password-123",
        )
        login = self.client.post(
            "/api/login/",
            {"username": "alex", "password": "secure-password-123"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data)
        self.assertIn("refresh", login.data)
        refresh = self.client.post(
            "/api/token/refresh/",
            {"refresh": login.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh.data)

        self.client.force_authenticate(user=user)
        profile = self.client.get(self.profile_url)
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertNotIn("password", profile.data)

        update = self.client.patch(
            self.profile_url,
            {"first_name": "Alexandra"},
            format="json",
        )
        self.assertEqual(update.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Alexandra")

    def test_profile_requires_authentication_and_email_conflicts_are_rejected(self):
        first = User.objects.create_user(
            username="first",
            email="first@example.com",
            password="secure-password-123",
        )
        second = User.objects.create_user(
            username="second",
            email="second@example.com",
            password="secure-password-123",
        )

        self.assertEqual(
            self.client.get(self.profile_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.force_authenticate(user=first)
        response = self.client.patch(
            self.profile_url,
            {"email": second.email.upper()},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        first.refresh_from_db()
        self.assertEqual(first.email, "first@example.com")

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            "/api/login/",
            {"username": "missing", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
