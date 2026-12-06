import re

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import noload, selectinload

import app.core.database as db
from app.core.models import (
    Exam,
    ExamSection,
    Question,
    QuestionOption,
    QuestionType,
    School,
    StudentExam,
    Subject,
    Teacher,
    User,
    generate_exam_code,
)
from app.exams.schemas import (
    ExamCreateRequest,
    ExamResponse,
    ExamUpdateRequest,
)

EXAM_OPTIONS = [
    selectinload(Exam.teacher).selectinload(Teacher.user),
    selectinload(Exam.teacher).selectinload(Teacher.school),
    selectinload(Exam.sections),
    selectinload(Exam.questions).selectinload(Question.options),
]


def normalize_subject(subject_val: str | Subject | None) -> Subject | None:
    """Normalize user or enum subject string to valid Subject enum value."""
    if not subject_val:
        return None
    val = (
        subject_val.value if hasattr(subject_val, "value") else str(subject_val).strip()
    )
    val_upper = val.upper().replace(" ", "_")
    mapping = {
        "MATHS": Subject.MATHS,
        "MATHEMATICS": Subject.MATHS,
        "MATH": Subject.MATHS,
        "SCIENCE": Subject.SCIENCE,
        "PHYSICS": Subject.SCIENCE,
        "CHEMISTRY": Subject.SCIENCE,
        "BIOLOGY": Subject.SCIENCE,
        "HISTORY": Subject.HISTORY,
        "LITERATURE": Subject.LITERATURE,
        "ENGLISH": Subject.LITERATURE,
        "ART": Subject.ART,
        "MUSIC": Subject.MUSIC,
        "PHYSICAL_EDUCATION": Subject.PHYSICAL_EDUCATION,
        "PE": Subject.PHYSICAL_EDUCATION,
        "PHYSICAL EDUCATION": Subject.PHYSICAL_EDUCATION,
    }
    return mapping.get(val_upper)


async def create_exam(
    exam_data: ExamCreateRequest, teacher_id: str, session: AsyncSession | None = None
) -> ExamResponse:
    section_map: dict[str, ExamSection] = {}
    questions_list: list[Question] = []

    if exam_data.questions:
        section_q_count: dict[str, int] = {}

        for q in exam_data.questions:
            sec_name = (q.section or "Section A").strip()
            if not sec_name:
                sec_name = "Section A"

            if sec_name not in section_map:
                match = re.match(r"^Section ([A-Z])$", sec_name)
                sort_order = (
                    (ord(match.group(1)) - ord("A") + 1)
                    if match
                    else len(section_map) + 1
                )
                q_type = (
                    q.questionType
                    if isinstance(q.questionType, QuestionType)
                    else (
                        QuestionType(str(q.questionType))
                        if q.questionType
                        else QuestionType.MULTIPLE_CHOICE
                    )
                )
                # A question's own penalty is stored on the question; the
                # section carries the exam-wide policy for the rest. (Taking
                # the first question's own penalty here made it the default
                # for every later question in the section.)
                sec_neg = (
                    float(exam_data.negativeMarks or 0.0)
                    if exam_data.negativeMarking
                    else 0.0
                )
                sec = ExamSection(
                    name=sec_name,
                    questionType=q_type,
                    marksPerQuestion=q.marks or 1,
                    negativeMarking=sec_neg > 0,
                    negativeMarks=sec_neg,
                    sortOrder=sort_order,
                )
                section_map[sec_name] = sec

            current_count = section_q_count.get(sec_name, 0) + 1
            section_q_count[sec_name] = current_count

            options: list[QuestionOption] = []
            if q.options:
                for idx, o in enumerate(q.options, start=1):
                    options.append(
                        QuestionOption(
                            text=o.text,
                            optionNumber=o.optionNumber if o.optionNumber else idx,
                            isCorrect=bool(o.isCorrect),
                            imageUrl=o.imageUrl,
                        )
                    )

            q_type = (
                q.questionType
                if isinstance(q.questionType, QuestionType)
                else (
                    QuestionType(str(q.questionType))
                    if q.questionType
                    else QuestionType.MULTIPLE_CHOICE
                )
            )

            # questionNumber defaults to 1, so only trust it when the client sent it;
            # otherwise every unnumbered question collides on (exam, number, section).
            q_num = (
                q.questionNumber
                if "questionNumber" in q.model_fields_set
                else current_count
            )
            question = Question(
                text=q.text,
                marks=q.marks if q.marks else 1,
                questionNumber=q_num,
                questionType=q_type,
                imageUrl=q.imageUrl,
                wordLimit=q.wordLimit,
                explanation=q.explanation,
                referenceAnswer=q.referenceAnswer,
                gradingRubric=q.gradingRubric,
                negativeMarks=q.negativeMarks,
                section=sec_name,
                examSection=section_map[sec_name],
                options=options,
            )
            questions_list.append(question)

    computed_max_marks = (
        sum(q.marks for q in questions_list)
        if questions_list
        else (exam_data.maxMarks or 1)
    )

    clean_code = (
        exam_data.examCode.strip()
        if exam_data.examCode and exam_data.examCode.strip()
        else generate_exam_code()
    )

    hashed_password = None
    if not exam_data.isPublic:
        if not exam_data.accessPassword or not exam_data.accessPassword.strip():
            raise ValueError("Private exams require an access password.")
        from app.core.security import hash_password

        hashed_password = hash_password(exam_data.accessPassword.strip())

    data = {
        "name": exam_data.name,
        "description": exam_data.description,
        "scheduledAt": exam_data.scheduledAt,
        "duration": exam_data.duration,
        "maxMarks": computed_max_marks,
        "instructions": exam_data.instructions,
        "isPublished": exam_data.isPublished,
        "isPublic": exam_data.isPublic,
        "accessPassword": hashed_password,
        # Results are only released through /release-results (pending-grading gate).
        "isResultsReleased": False,
        "negativeMarking": exam_data.negativeMarking,
        "negativeMarks": float(exam_data.negativeMarks or 0.0),
        "type": exam_data.type,
        "teacherId": teacher_id,
        "questions": questions_list,
        "sections": list(section_map.values()),
        "examCode": clean_code,
    }

    normalized_subj = normalize_subject(exam_data.subject)
    if normalized_subj:
        data["subject"] = normalized_subj

    async def _do_create(s: AsyncSession):
        # Guard against code collision
        code_stmt = select(Exam.id).where(Exam.examCode == clean_code)
        if (await s.execute(code_stmt)).scalar_one_or_none():
            data["examCode"] = generate_exam_code()

        exam = Exam(**data)
        s.add(exam)
        await s.commit()
        await s.refresh(exam)

        stmt = select(Exam).where(Exam.id == exam.id).options(*EXAM_OPTIONS)
        created = (await s.execute(stmt)).scalar_one()
        return ExamResponse.model_validate(created)

    if session:
        return await _do_create(session)
    async with db.get_session() as s:
        return await _do_create(s)


async def get_exam_by_id(
    exam_id: str, session: AsyncSession | None = None
) -> ExamResponse | None:

    async def _do_get(s: AsyncSession):
        stmt = select(Exam).where(Exam.id == exam_id).options(*EXAM_OPTIONS)
        exam = (await s.execute(stmt)).scalar_one_or_none()
        return ExamResponse.model_validate(exam) if exam else None

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_exams_by_teacher(
    teacher_id: str, session: AsyncSession | None = None
) -> list[ExamResponse]:

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Exam)
            .where(Exam.teacherId == teacher_id)
            .options(*EXAM_OPTIONS)
            .order_by(Exam.createdAt.desc())
        )
        exams = (await s.execute(stmt)).scalars().all()
        return [ExamResponse.model_validate(e) for e in exams]

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_exams_by_school(
    school_id: str, session: AsyncSession | None = None
) -> list[ExamResponse]:
    """Retrieve all exams created by all teachers in a specific school (for Principals/Admins)."""

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Exam)
            .join(Exam.teacher)
            .where(Teacher.schoolId == school_id)
            .options(*EXAM_OPTIONS)
            .order_by(Exam.createdAt.desc())
        )
        exams = (await s.execute(stmt)).scalars().unique().all()
        return [ExamResponse.model_validate(e) for e in exams]

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_all_exams_admin(
    session: AsyncSession | None = None,
) -> list[ExamResponse]:
    """Retrieve all exams in system (Admin only)."""

    async def _do_get(s: AsyncSession):
        stmt = select(Exam).options(*EXAM_OPTIONS).order_by(Exam.createdAt.desc())
        exams = (await s.execute(stmt)).scalars().unique().all()
        return [ExamResponse.model_validate(e) for e in exams]

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_published_exams(
    name=None,
    exam_type=None,
    teacher_name=None,
    school_name=None,
    subject=None,
    school_id=None,
    code=None,
    session: AsyncSession | None = None,
):
    async def _do_get(s: AsyncSession):
        stmt = select(Exam).where(Exam.isPublished == True).options(*EXAM_OPTIONS)  # noqa: E712

        if code:
            stmt = stmt.where(Exam.examCode.ilike(f"%{code.strip()}%"))
        elif name:
            stmt = stmt.where(
                (Exam.name.ilike(f"%{name}%")) | (Exam.examCode.ilike(f"%{name}%"))
            )
        if exam_type:
            stmt = stmt.where(Exam.type == exam_type)
        if subject:
            stmt = stmt.where(Exam.subject == subject)

        if teacher_name or school_name or school_id:
            stmt = stmt.join(Exam.teacher)
            if teacher_name:
                stmt = stmt.join(Teacher.user).where(
                    User.name.ilike(f"%{teacher_name}%")
                )
            if school_name:
                stmt = stmt.join(Teacher.school).where(
                    School.name.ilike(f"%{school_name}%")
                )
            if school_id:
                stmt = stmt.where(Teacher.schoolId == school_id)

        exams = (await s.execute(stmt)).scalars().unique().all()
        return [ExamResponse.model_validate(e) for e in exams]

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def get_published_exams_for_student(
    student_id: str,
    school_id: str,
    name=None,
    exam_type=None,
    subject=None,
    code=None,
    limit: int | None = None,
    offset: int = 0,
    session: AsyncSession | None = None,
) -> list[dict]:
    """Published exams of the student's school, each with that student's attempt.

    The list never carries questions (the router strips them), so it loads
    only a question count per exam and only this student's attempts. It used
    to eager-load every question, option and every student's attempt for
    every exam in the school.
    """

    async def _do_get(s: AsyncSession):
        stmt = (
            select(Exam)
            .join(Exam.teacher)
            .where(Exam.isPublished == True, Teacher.schoolId == school_id)  # noqa: E712
            .options(
                selectinload(Exam.teacher).selectinload(Teacher.user),
                selectinload(Exam.teacher).selectinload(Teacher.school),
                selectinload(Exam.sections),
                noload(Exam.questions),
            )
            .order_by(Exam.createdAt, Exam.id)
        )

        if code:
            stmt = stmt.where(Exam.examCode.ilike(f"%{code.strip()}%"))
        elif name:
            stmt = stmt.where(
                (Exam.name.ilike(f"%{name}%")) | (Exam.examCode.ilike(f"%{name}%"))
            )
        if exam_type:
            stmt = stmt.where(Exam.type == exam_type)
        if subject:
            stmt = stmt.where(Exam.subject == subject)
        if offset:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)

        exams = (await s.execute(stmt)).scalars().unique().all()
        exam_ids = [e.id for e in exams]
        question_counts: dict[str, int] = {}
        attempts: dict[str, tuple[str, object]] = {}
        if exam_ids:
            count_rows = await s.execute(
                select(Question.examId, func.count(Question.id))
                .where(Question.examId.in_(exam_ids))
                .group_by(Question.examId)
            )
            question_counts = {exam_id: int(n) for exam_id, n in count_rows.all()}
            attempt_rows = await s.execute(
                select(StudentExam.examId, StudentExam.id, StudentExam.status).where(
                    StudentExam.studentId == student_id,
                    StudentExam.examId.in_(exam_ids),
                )
            )
            for exam_id, attempt_id, attempt_status in attempt_rows.all():
                attempts.setdefault(exam_id, (attempt_id, attempt_status))

        results = []
        for e in exams:
            e_dict = ExamResponse.model_validate(e).model_dump()
            e_dict["questions"] = None
            e_dict["questionCount"] = question_counts.get(e.id, 0)

            attempt = attempts.get(e.id)
            if attempt:
                attempt_id, st_status = attempt
                e_dict["studentStatus"] = (
                    st_status.value if hasattr(st_status, "value") else str(st_status)
                )
                e_dict["attemptId"] = attempt_id
            else:
                e_dict["studentStatus"] = "NOT_ATTEMPTED"
                e_dict["attemptId"] = None

            results.append(e_dict)

        return results

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def update_exam(
    exam_id: str, update_data: ExamUpdateRequest, session: AsyncSession | None = None
) -> ExamResponse | None:
    update_dict = update_data.model_dump(exclude_unset=True, exclude={"questions"})
    if "subject" in update_dict:
        update_dict["subject"] = normalize_subject(update_dict["subject"])

    async def _do_update(s: AsyncSession):
        stmt = select(Exam).where(Exam.id == exam_id).options(*EXAM_OPTIONS)
        exam = (await s.execute(stmt)).scalar_one_or_none()
        if not exam:
            return None

        # Handle accessPassword and isPublic safely
        new_pwd = update_dict.pop("accessPassword", None)
        if new_pwd is not None:
            if new_pwd.strip():
                from app.core.security import hash_password

                exam.accessPassword = hash_password(new_pwd.strip())
            elif update_dict.get("isPublic") is True:
                exam.accessPassword = None
            # If new_pwd is empty/None and isPublic is not True, preserve existing password hash
        elif update_dict.get("isPublic") is True:
            exam.accessPassword = None

        if update_dict.get("isPublic") is False and not exam.accessPassword:
            raise ValueError("Private exams require an access password.")

        for k, v in update_dict.items():
            setattr(exam, k, v)

        await s.commit()

        res_stmt = select(Exam).where(Exam.id == exam_id).options(*EXAM_OPTIONS)
        updated = (await s.execute(res_stmt)).scalar_one_or_none()
        return ExamResponse.model_validate(updated) if updated else None

    if session:
        return await _do_update(session)
    async with db.get_session() as s:
        return await _do_update(s)


async def has_pending_subjective_answers(
    exam_id: str, session: AsyncSession | None = None
) -> bool:
    """Check if any student submission for this exam has subjective answers still pending grading."""

    async def _do_check(s: AsyncSession) -> bool:
        from app.core.models import GradingStatus, StudentExam, StudentExamAnswer
        from app.grading.crud import GRADABLE_ATTEMPT_STATUSES

        stmt = (
            select(StudentExamAnswer.id)
            .join(StudentExamAnswer.studentExam)
            .where(
                StudentExam.examId == exam_id,
                # EXPIRED attempts are scored from drafts and still gradable, so
                # their pending subjective answers also block releasing results.
                StudentExam.status.in_(GRADABLE_ATTEMPT_STATUSES),
                StudentExamAnswer.gradingStatus == GradingStatus.PENDING,
            )
            .limit(1)
        )
        res = (await s.execute(stmt)).scalar_one_or_none()
        return res is not None

    if session:
        return await _do_check(session)
    async with db.get_session() as s:
        return await _do_check(s)


async def release_results(
    exam_id: str, session: AsyncSession | None = None
) -> ExamResponse | None:
    async def _do_release(s: AsyncSession):
        stmt = select(Exam).where(Exam.id == exam_id).options(*EXAM_OPTIONS)
        exam = (await s.execute(stmt)).scalar_one_or_none()
        if not exam:
            return None

        exam.isResultsReleased = True
        await s.commit()

        res_stmt = select(Exam).where(Exam.id == exam_id).options(*EXAM_OPTIONS)
        updated = (await s.execute(res_stmt)).scalar_one_or_none()
        return ExamResponse.model_validate(updated) if updated else None

    if session:
        return await _do_release(session)
    async with db.get_session() as s:
        return await _do_release(s)


async def get_exam_results(
    exam_id: str, session: AsyncSession | None = None
) -> list[dict]:
    """Get all student attempt results for an exam with ranking, marks, and percentages."""
    from app.attempts.completion import (
        attempts_with_pending_grading,
        is_finished,
        is_pending_grading,
    )
    from app.core.models import Student, StudentExam

    async def _do_get(s: AsyncSession):
        exam_stmt = select(Exam).where(Exam.id == exam_id)
        exam = (await s.execute(exam_stmt)).scalar_one_or_none()
        max_marks = exam.maxMarks if exam and exam.maxMarks > 0 else 1

        stmt = (
            select(StudentExam)
            .where(StudentExam.examId == exam_id)
            .options(
                selectinload(StudentExam.student).selectinload(Student.user),
            )
            .order_by(StudentExam.marksObtained.desc(), StudentExam.id.asc())
        )
        results = (await s.execute(stmt)).scalars().all()
        # Finished attempts rank first; in-progress attempts follow unranked by score.
        results = sorted(results, key=lambda se: not is_finished(se.status))
        pending_ids = await attempts_with_pending_grading(s, [se.id for se in results])
        items = []
        for i, se in enumerate(results):
            student = se.student
            user = student.user if student else None
            items.append(
                {
                    "rank": i + 1,
                    "attemptId": se.id,
                    "studentId": student.id if student else "",
                    "studentName": user.name if user else "Unknown",
                    "rollNo": student.rollNo if student else "",
                    "marksObtained": se.marksObtained,
                    "maxMarks": exam.maxMarks if exam else 0,
                    "percentage": round((se.marksObtained / max_marks) * 100, 2),
                    "status": (
                        se.status.value
                        if hasattr(se.status, "value")
                        else str(se.status)
                    ),
                    "warningCount": se.warningCount,
                    "startedAt": se.startedAt,
                    "submittedAt": se.submittedAt,
                    "hasPendingGrading": is_pending_grading(
                        se.status, se.id, pending_ids
                    ),
                }
            )
        return items

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def delete_exam(exam_id: str, session: AsyncSession | None = None) -> bool:
    """Delete an exam and its associated questions and attempts."""

    async def _do_delete(s: AsyncSession):
        stmt = select(Exam).where(Exam.id == exam_id)
        exam = (await s.execute(stmt)).scalar_one_or_none()
        if not exam:
            return False
        await s.delete(exam)
        await s.commit()
        return True

    if session:
        return await _do_delete(session)
    async with db.get_session() as s:
        return await _do_delete(s)


async def migrate_legacy_exam_passwords(session: AsyncSession) -> int:
    """Safely migrate any legacy plaintext exam accessPassword values to bcrypt hashes.

    Identifies rows where accessPassword is not null, not empty, and not already a bcrypt hash.
    Hashes each plaintext password using hash_password() and updates the row.
    Never logs plaintext passwords.
    Returns the count of migrated exam passwords.
    """
    from app.core.security import hash_password, is_password_hash

    stmt = select(Exam).where(Exam.accessPassword.isnot(None))
    exams = (await session.execute(stmt)).scalars().all()
    migrated_count = 0
    for exam in exams:
        pwd = exam.accessPassword
        if pwd and not is_password_hash(pwd):
            clean_pwd = pwd.strip()
            if clean_pwd:
                exam.accessPassword = hash_password(clean_pwd)
                migrated_count += 1
            else:
                exam.accessPassword = None
                migrated_count += 1
    if migrated_count > 0:
        await session.commit()
    return migrated_count
