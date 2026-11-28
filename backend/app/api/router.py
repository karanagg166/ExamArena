from fastapi import APIRouter

from app.ai.api.router import router as ai_router
from app.analytics.router import router as analytics_router
from app.answer_keys.router import router as answer_keys_router
from app.attempts.router import router as attempts_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.course_materials.router import router as course_materials_router
from app.exams.router import router as exams_router
from app.grading.router import exam_grading_router
from app.grading.router import router as grading_router
from app.imports.router import router as imports_router
from app.join_requests.router import router as join_requests_router
from app.principals.router import router as principals_router
from app.questions.router import router as questions_router
from app.school.router import router as school_router
from app.school_class.router import router as school_class_router
from app.sections.router import router as sections_router
from app.students.router import router as students_router
from app.teacher_requests.router import router as teacher_requests_router
from app.teachers.router import router as teachers_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(audit_router)
api_router.include_router(students_router)
api_router.include_router(join_requests_router)
api_router.include_router(teacher_requests_router)
api_router.include_router(teachers_router)
api_router.include_router(principals_router)
api_router.include_router(school_router)
api_router.include_router(school_class_router)
api_router.include_router(exams_router)
api_router.include_router(sections_router)
api_router.include_router(questions_router)
api_router.include_router(attempts_router)
api_router.include_router(imports_router)
api_router.include_router(answer_keys_router)
api_router.include_router(grading_router)
api_router.include_router(exam_grading_router)
api_router.include_router(course_materials_router)
api_router.include_router(analytics_router)
api_router.include_router(ai_router)
