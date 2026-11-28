from datetime import datetime
from unittest.mock import MagicMock

import pytest

from tests.dummy_data.exams import make_fake_exam
from tests.dummy_data.students import make_fake_student
from tests.dummy_data.teachers import make_fake_teacher


def make_teacher_info_dict():
    return {
        "id": "clxfake_teacher_001",
        "schoolId": "clxfake_school_001",
        "user": {"name": "Teacher User"},
        "school": {"id": "clxfake_school_001", "name": "Test School"},
    }


def make_student_exam_dict():
    return {
        "id": "clxfake_exam_001",
        "examCode": "EXM-A7B8C9",
        "name": "Midterm Maths",
        "description": "Test description",
        "scheduledAt": datetime(2026, 1, 1),
        "duration": 60,
        "maxMarks": 100,
        "isPublished": True,
        "type": "MIDTERM",
        "createdAt": datetime(2026, 1, 1),
        "updatedAt": datetime(2026, 1, 1),
        "teacher": make_teacher_info_dict(),
        "questions": [],
        "studentStatus": "IN_PROGRESS",
        "attemptId": "clxfake_se_001",
    }


def make_question_with_solution() -> MagicMock:
    option = MagicMock()
    option.id = "opt_1"
    option.questionId = "q_1"
    option.text = "4"
    option.optionNumber = 1
    option.imageUrl = None
    option.isCorrect = True

    question = MagicMock()
    question.id = "q_1"
    question.text = "What is 2 + 2?"
    question.marks = 1
    question.negativeMarks = None
    question.questionNumber = 1
    question.questionType = "MULTIPLE_CHOICE"
    question.imageUrl = None
    question.wordLimit = None
    question.explanation = "2 + 2 is 4"
    question.examId = "clxfake_exam_001"
    question.sectionId = None
    question.section = "Section A"
    question.createdAt = datetime(2026, 1, 1)
    question.updatedAt = datetime(2026, 1, 1)
    question.options = [option]
    return question


@pytest.mark.asyncio
class TestExamsApi:
    # ── POST /api/v1/exams ─────────────────────────────────────
    async def test_create_exam_success(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        fake_teacher = make_fake_teacher()
        mock_exams_db["get_teacher_by_user_id"].return_value = fake_teacher

        fake_exam = make_fake_exam()
        mock_exams_db["create_exam"].return_value = fake_exam

        payload = {
            "name": "Midterm Maths",
            "description": "Test description",
            "scheduledAt": "2026-06-03T14:44:52Z",
            "duration": 60,
            "maxMarks": 100,
            "type": "MIDTERM",
            "isPublished": False,
        }
        response = await client.post("/api/v1/exams", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["id"] == fake_exam.id

    async def test_create_exam_not_teacher(self, client, override_auth, mock_exams_db):
        override_auth(role="STUDENT")
        mock_exams_db["get_teacher_by_user_id"].return_value = None

        payload = {
            "name": "Midterm Maths",
            "description": "Test description",
            "scheduledAt": "2026-06-03T14:44:52Z",
            "duration": 60,
            "maxMarks": 100,
            "type": "MIDTERM",
            "isPublished": False,
        }
        response = await client.post("/api/v1/exams", json=payload)
        assert response.status_code == 403
        assert "Only teachers can manage exams" in response.json()["detail"]

    async def test_create_exam_crud_exception(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="TEACHER")
        mock_exams_db["get_teacher_by_user_id"].return_value = make_fake_teacher()
        mock_exams_db["create_exam"].side_effect = Exception("Database error")

        payload = {
            "name": "Midterm Maths",
            "description": "Test description",
            "scheduledAt": "2026-06-03T14:44:52Z",
            "duration": 60,
            "maxMarks": 100,
            "type": "MIDTERM",
            "isPublished": False,
        }
        response = await client.post("/api/v1/exams", json=payload)
        assert response.status_code == 500
        assert "Failed to create exam" in response.json()["detail"]

    # ── GET /api/v1/exams ──────────────────────────────────────
    async def test_list_my_exams_success(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        mock_exams_db["get_teacher_by_user_id"].return_value = make_fake_teacher()
        fake_exam = make_fake_exam()
        mock_exams_db["get_exams_by_teacher"].return_value = [fake_exam]

        response = await client.get("/api/v1/exams")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == fake_exam.id

    async def test_list_my_exams_not_teacher(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="STUDENT")
        mock_exams_db["get_teacher_by_user_id"].return_value = None

        response = await client.get("/api/v1/exams")
        assert response.status_code == 403

    # ── GET /api/v1/exams/public ───────────────────────────────
    async def test_public_as_teacher(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        teacher = make_fake_teacher({"schoolId": "school_123"})
        mock_exams_db["get_teacher_by_user_id"].return_value = teacher

        fake_exam = make_fake_exam()
        mock_exams_db["get_published_exams"].return_value = [fake_exam]

        response = await client.get("/api/v1/exams/public")
        assert response.status_code == 200
        mock_exams_db["get_published_exams"].assert_called_once_with(
            name=None,
            exam_type=None,
            teacher_name=None,
            school_name=None,
            subject=None,
            school_id="school_123",
            code=None,
        )

    async def test_public_as_student(self, client, override_auth, mock_exams_db):
        override_auth(role="STUDENT")
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = (
            make_fake_student({"schoolId": "school_123"})
        )
        fake_exam = make_fake_exam()
        mock_exams_db["get_published_exams"].return_value = [fake_exam]

        response = await client.get("/api/v1/exams/public")
        assert response.status_code == 200
        # Students only ever see published exams from their own school.
        mock_exams_db["get_published_exams"].assert_called_once_with(
            name=None,
            exam_type=None,
            teacher_name=None,
            school_name=None,
            subject=None,
            school_id="school_123",
            code=None,
        )

    async def test_public_as_student_without_school_returns_empty(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="STUDENT")
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = (
            make_fake_student({"schoolId": None})
        )

        response = await client.get("/api/v1/exams/public")

        assert response.status_code == 200
        assert response.json() == []
        mock_exams_db["get_published_exams"].assert_not_called()

    async def test_public_exam_never_exposes_password_or_solutions(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="STUDENT")
        fake_exam = make_fake_exam(
            {
                "isPublished": True,
                "accessPassword": "Secret-Case-123",
                "questions": [make_question_with_solution()],
            }
        )
        mock_exams_db["get_published_exams"].return_value = [fake_exam]

        response = await client.get("/api/v1/exams/public")

        assert response.status_code == 200
        assert response.json()[0]["accessPassword"] is None
        assert response.json()[0]["questionCount"] == 1
        assert response.json()[0]["questions"] == []

    async def test_public_with_filters(self, client, override_auth, mock_exams_db):
        override_auth(role="STUDENT")
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = (
            make_fake_student({"schoolId": "school_123"})
        )
        mock_exams_db["get_published_exams"].return_value = []

        response = await client.get(
            "/api/v1/exams/public?name=maths&type=MIDTERM&subject=MATHS"
        )
        assert response.status_code == 200
        mock_exams_db["get_published_exams"].assert_called_once_with(
            name="maths",
            exam_type="MIDTERM",
            teacher_name=None,
            school_name=None,
            subject="MATHS",
            school_id="school_123",
            code=None,
        )

    # ── GET /api/v1/exams/student ──────────────────────────────
    async def test_student_exams_success(self, client, override_auth, mock_exams_db):
        override_auth(role="STUDENT")
        student = make_fake_student({"schoolId": "school_123"})
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = student

        exam_dict = make_student_exam_dict()
        mock_exams_db["get_published_exams_for_student"].return_value = [exam_dict]

        response = await client.get("/api/v1/exams/student")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["id"] == exam_dict["id"]
        assert data[0]["studentStatus"] == "IN_PROGRESS"

    async def test_student_exams_not_student(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="TEACHER")

        response = await client.get("/api/v1/exams/student")
        assert response.status_code == 403

    async def test_student_exams_no_profile(self, client, override_auth, mock_exams_db):
        override_auth(role="STUDENT")
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = None

        response = await client.get("/api/v1/exams/student")
        assert response.status_code == 400
        assert "Student profile not found" in response.json()["detail"]

    # ── GET /api/v1/exams/{exam_id} ─────────────────────────────
    async def test_get_exam_teacher(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        mock_exams_db["get_teacher_by_user_id"].return_value = make_fake_teacher()
        fake_exam = make_fake_exam()
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        response = await client.get(f"/api/v1/exams/{fake_exam.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == fake_exam.id

    async def test_get_exam_not_found(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        mock_exams_db["get_exam_by_id"].return_value = None

        response = await client.get("/api/v1/exams/clxfake_exam_999")
        assert response.status_code == 404
        assert "Exam not found" in response.json()["detail"]

    async def test_get_exam_student_strips_questions(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="STUDENT")
        student = make_fake_student()
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = student

        # Mock exam with a mock question
        q1 = MagicMock()
        q1.id = "q1"
        q1.text = "Question 1"
        q1.marks = 1
        q1.negativeMarks = None
        q1.questionNumber = 1
        q1.questionType = "MULTIPLE_CHOICE"
        q1.imageUrl = None
        q1.wordLimit = None
        q1.explanation = "Answer explanation"
        q1.examId = "clxfake_exam_001"
        q1.sectionId = None
        q1.section = "Section A"
        q1.createdAt = datetime(2026, 1, 1)
        q1.updatedAt = datetime(2026, 1, 1)
        q1.options = []
        fake_exam = make_fake_exam({"questions": [q1], "isPublished": True})
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        # Student hasn't started exam yet -> scalar_one_or_none returns None
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_exams_db["mock_session"].execute.return_value = mock_result

        response = await client.get(f"/api/v1/exams/{fake_exam.id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == fake_exam.id
        assert data["questionCount"] == 1
        assert data["questions"] == []  # stripped!

    async def test_active_exam_hides_solution_flags_from_student(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="STUDENT")
        mock_exams_db["student_crud_get_student_by_user_id"].return_value = (
            make_fake_student()
        )
        fake_exam = make_fake_exam(
            {
                "isPublished": True,
                "accessPassword": "Secret-Case-123",
                "questions": [make_question_with_solution()],
            }
        )
        mock_exams_db["get_exam_by_id"].return_value = fake_exam
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = MagicMock(status="IN_PROGRESS")
        mock_exams_db["mock_session"].execute.return_value = mock_result

        response = await client.get(f"/api/v1/exams/{fake_exam.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["accessPassword"] is None
        assert data["questions"][0]["explanation"] is None
        assert data["questions"][0]["options"][0]["isCorrect"] is False

    # ── PATCH /api/v1/exams/{exam_id} ───────────────────────────
    async def test_patch_success(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        teacher = make_fake_teacher()
        mock_exams_db["get_teacher_by_user_id"].return_value = teacher

        fake_exam = make_fake_exam({"teacherId": teacher.id})
        # Note: exam.teacher.id must match teacher.id
        fake_exam.teacher.id = teacher.id
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        updated_exam = make_fake_exam({"name": "Updated Name"})
        mock_exams_db["update_exam"].return_value = updated_exam

        response = await client.patch(
            f"/api/v1/exams/{fake_exam.id}", json={"name": "Updated Name"}
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Updated Name"

    async def test_patch_not_found(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        mock_exams_db["get_teacher_by_user_id"].return_value = make_fake_teacher()
        mock_exams_db["get_exam_by_id"].return_value = None

        response = await client.patch(
            "/api/v1/exams/clxfake_exam_999", json={"name": "Updated Name"}
        )
        assert response.status_code == 404

    async def test_patch_not_owner(self, client, override_auth, mock_exams_db):
        override_auth(role="TEACHER")
        teacher = make_fake_teacher({"id": "teacher_1"})
        mock_exams_db["get_teacher_by_user_id"].return_value = teacher

        fake_exam = make_fake_exam()
        fake_exam.teacher.id = "teacher_2"  # other teacher owner
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        response = await client.patch(
            f"/api/v1/exams/{fake_exam.id}", json={"name": "Updated Name"}
        )
        assert response.status_code == 403

    # ── GET /api/v1/exams/{exam_id}/results ────────────────────
    async def test_get_exam_results_teacher_owner(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="TEACHER")
        teacher = make_fake_teacher({"id": "teacher_owner_1"})
        mock_exams_db["get_teacher_by_user_id"].return_value = teacher

        fake_exam = make_fake_exam()
        fake_exam.teacher.id = "teacher_owner_1"
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        mock_scoreboard = [
            {
                "rank": 1,
                "attemptId": "attempt_1",
                "studentId": "std_1",
                "studentName": "Alice Wonder",
                "rollNo": "01",
                "marksObtained": 95,
                "maxMarks": 100,
                "percentage": 95.0,
                "status": "GRADED",
            }
        ]
        mock_exams_db["get_exam_results"].return_value = mock_scoreboard

        response = await client.get(f"/api/v1/exams/{fake_exam.id}/results")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["attemptId"] == "attempt_1"
        assert data[0]["studentName"] == "Alice Wonder"
        assert data[0]["marksObtained"] == 95

    async def test_get_exam_results_principal_access(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="PRINCIPAL")
        principal_teacher = make_fake_teacher({"schoolId": "school_123"})
        mock_exams_db["get_teacher_by_user_id"].return_value = principal_teacher

        fake_exam = make_fake_exam()
        fake_exam.teacher.schoolId = "school_123"
        fake_exam.teacher.school = MagicMock(id="school_123")
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        mock_exams_db["get_exam_results"].return_value = []
        response = await client.get(f"/api/v1/exams/{fake_exam.id}/results")
        assert response.status_code == 200
        assert response.json() == []

    async def test_get_exam_results_unauthorized_teacher(
        self, client, override_auth, mock_exams_db
    ):
        override_auth(role="TEACHER")
        teacher = make_fake_teacher({"id": "teacher_other"})
        mock_exams_db["get_teacher_by_user_id"].return_value = teacher

        fake_exam = make_fake_exam()
        fake_exam.teacher.id = "teacher_owner"
        mock_exams_db["get_exam_by_id"].return_value = fake_exam

        response = await client.get(f"/api/v1/exams/{fake_exam.id}/results")
        assert response.status_code == 403
