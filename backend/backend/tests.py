from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import Application, Job, Profile, RecruiterProfile


class EmployerWorkflowTests(APITestCase):
    def test_registered_employer_can_publish_and_close_a_job(self):
        registration = self.client.post(
            "/employer/register",
            {
                "full_name": "Jordan Recruiter",
                "email": "jordan@acme.test",
                "mobile": "9876543210",
                "password": "C0mpl3x-Password!2026",
                "company_name": "Acme Studio",
            },
            format="json",
        )
        self.assertEqual(registration.status_code, 201)

        login = self.client.post(
            "/login",
            {"email": "jordan@acme.test", "password": "C0mpl3x-Password!2026", "role": "employer"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["user"]["role"], "employer")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")

        created = self.client.post(
            "/employer/jobs",
            {
                "title": "Product Designer",
                "description": "Design thoughtful experiences.",
                "experience": "1-3",
                "location": "Remote",
                "salary_range": "₹8-12 LPA",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["company"], "Acme Studio")
        self.assertEqual(list(Job.objects.filter(status="active").values_list("id", flat=True)), [created.data["id"]])

        closed = self.client.patch(
            f"/employer/jobs/{created.data['id']}/status",
            {"status": "closed"},
            format="json",
        )
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(self.client.get("/jobs").data, [])

    def test_employer_can_search_and_update_owned_applications(self):
        employer = User.objects.create_user(username="hiring@acme.test", email="hiring@acme.test")
        RecruiterProfile.objects.create(
            user=employer,
            full_name="Hiring Manager",
            company_name="Acme Studio",
        )
        candidate = User.objects.create_user(
            username="alex.morgan@example.test",
            email="alex.morgan@example.test",
            first_name="Alex",
            last_name="Morgan",
        )
        Profile.objects.create(
            user=candidate,
            phone="9876543210",
            degree="BSc",
            university="Example University",
            graduation_year=2024,
            work_type="Remote",
            expected_salary=10,
            skills="Design",
            resume="resumes/alex.pdf",
        )
        job = Job.objects.create(
            title="Product Designer",
            description="Design thoughtful experiences.",
            experience="1-3",
            company="Acme Studio",
            location="Remote",
            created_by=employer,
        )
        application = Application.objects.create(job=job, applicant=candidate)
        self.client.force_authenticate(user=employer)

        for search in ("Alex", "9876543210", "alex.morgan@example.test"):
            with self.subTest(search=search):
                response = self.client.get("/employer/applications", {"q": search})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([item["id"] for item in response.data], [application.id])

        status_response = self.client.patch(
            f"/employer/applications/{application.id}/status",
            {"status": "shortlisted"},
            format="json",
        )
        self.assertEqual(status_response.status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.status, "shortlisted")

