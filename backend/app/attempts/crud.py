from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import app.core.database as db
from app.attempts.schemas import (
    StudentDraftAnswerItem,
    StudentExamCreate,
    StudentExamDraftResponse,
    StudentExamDraftUpdate,
    StudentExamResponse,
    StudentExamSubmit,
)
from app.audit.actions import AuditAction, AuditResourceType
from app.audit.service import record_audit_event
from app.core.models import (
    Correctness,
    Exam,
    GradingStatus,
    Question,
    QuestionType,
    SelectedOption,
    StudentExam,
    StudentExamAnswer,
    StudentExamStatus,
    generate_uuid,
)
from app.core.redis import redis_client

AttemptStatus = StudentExamStatus
from app.students.crud import get_student_by_user_id

STUDENT_EXAM_OPTIONS = [
    selectinload(StudentExam.exam),
    selectinload(StudentExam.answers).selectinload(StudentExamAnswer.selectedOptions),
]

_IN_MEMORY_DRAFT_SEQS: dict[str, int] = {}


async def _get_draft_sequence(attempt_id: str) -> int:
    key = f"attempt_draft_seq:{attempt_id}"
    try:
        if redis_client:
            val = await redis_client.get(key)
            if val is not None:
                return int(val)
    except Exception:
        pass
    return _IN_MEMORY_DRAFT_SEQS.get(attempt_id, -1)


async def _set_draft_sequence(attempt_id: str, sequence: int) -> None:
    key = f"attempt_draft_seq:{attempt_id}"
    _IN_MEMORY_DRAFT_SEQS[attempt_id] = sequence
    try:
        if redis_client:
            await redis_client.set(key, str(sequence), ex=86400)
    except Exception:
        pass


def _auto_grade_answers(db_attempt: StudentExam) -> tuple[float, bool]:
    """Score objective answers in place and report pending subjective answers.

    Shared by explicit submission and by deadline expiry so a student who runs
    out of time is still credited for the answers they saved.
    """
    exam = db_attempt.exam
    questions_by_id = {q.id: q for q in (exam.questions or [])}
    sections_by_id = {sec.id: sec for sec in (exam.sections or [])}
    sections_by_name = {sec.name: sec for sec in (exam.sections or [])}

    total_marks_obtained = 0.0
    has_pending_subjective = False

    for db_ans in db_attempt.answers or []:
        # Auto-grade based on question type
        q = questions_by_id.get(db_ans.questionId)
        if not q:
            continue

        q_marks = float(q.marks)

        # Determine section-level negative marking policy
        section_obj = (
            q.examSection
            or (sections_by_id.get(q.sectionId) if q.sectionId else None)
            or (sections_by_name.get(q.section) if q.section else None)
        )
        if section_obj:
            sec_has_neg = section_obj.negativeMarking
            sec_neg_marks = float(section_obj.negativeMarks)
        else:
            sec_has_neg = exam.negativeMarking
            sec_neg_marks = float(exam.negativeMarks)

        q_neg = getattr(q, "negativeMarks", None)
        if q_neg is not None:
            neg_marks = float(q_neg)
            has_neg = True
        elif sec_has_neg:
            neg_marks = sec_neg_marks
            has_neg = sec_neg_marks > 0
        else:
            neg_marks = 0.0
            has_neg = False

        penalty = abs(neg_marks) if (has_neg and neg_marks > 0) else 0.0

        selected_opt_ids = {so.optionId for so in (db_ans.selectedOptions or [])}
        correct_opt_ids = {opt.id for opt in (q.options or []) if opt.isCorrect}

        if db_ans.questionType in (
            QuestionType.MULTIPLE_CHOICE,
            QuestionType.TRUE_FALSE,
        ):
            if not selected_opt_ids:
                db_ans.marksAwarded = 0.0
                db_ans.isCorrect = Correctness.INCORRECT
                db_ans.gradingStatus = GradingStatus.AUTO_GRADED
            elif selected_opt_ids == correct_opt_ids:
                db_ans.marksAwarded = q_marks
                db_ans.isCorrect = Correctness.FULLY_CORRECT
                db_ans.gradingStatus = GradingStatus.AUTO_GRADED
                total_marks_obtained += q_marks
            else:
                db_ans.marksAwarded = -penalty
                db_ans.isCorrect = Correctness.INCORRECT
                db_ans.gradingStatus = GradingStatus.AUTO_GRADED
                total_marks_obtained -= penalty

        elif db_ans.questionType == QuestionType.MULTIPLE_SELECT:
            if not selected_opt_ids:
                db_ans.marksAwarded = 0.0
                db_ans.isCorrect = Correctness.INCORRECT
                db_ans.gradingStatus = GradingStatus.AUTO_GRADED
            else:
                wrong_selected = selected_opt_ids - correct_opt_ids
                right_selected = selected_opt_ids & correct_opt_ids
                c_count = len(correct_opt_ids)

                if wrong_selected:
                    # At least 1 wrong option selected
                    db_ans.marksAwarded = -penalty
                    db_ans.isCorrect = Correctness.INCORRECT
                    db_ans.gradingStatus = GradingStatus.AUTO_GRADED
                    total_marks_obtained -= penalty
                elif selected_opt_ids == correct_opt_ids:
                    # All correct and none wrong
                    db_ans.marksAwarded = q_marks
                    db_ans.isCorrect = Correctness.FULLY_CORRECT
                    db_ans.gradingStatus = GradingStatus.AUTO_GRADED
                    total_marks_obtained += q_marks
                elif right_selected and c_count > 0:
                    # Partial subset of correct options with 0 wrong options
                    partial_marks = round(
                        (len(right_selected) / c_count) * q_marks, 2
                    )
                    db_ans.marksAwarded = partial_marks
                    db_ans.isCorrect = Correctness.PARTIALLY_CORRECT
                    db_ans.gradingStatus = GradingStatus.AUTO_GRADED
                    total_marks_obtained += partial_marks
                else:
                    db_ans.marksAwarded = 0.0
                    db_ans.isCorrect = Correctness.INCORRECT
                    db_ans.gradingStatus = GradingStatus.AUTO_GRADED

        elif db_ans.questionType in (
            QuestionType.SHORT_ANSWER,
            QuestionType.ESSAY,
        ):
            has_pending_subjective = True
            db_ans.gradingStatus = GradingStatus.PENDING

    return total_marks_obtained, has_pending_subjective


async def _expire_and_score_attempt(
    db_attempt: StudentExam, s: AsyncSession, now: datetime
) -> None:
    """Close an overdue attempt: score saved drafts, mark EXPIRED, commit."""
    total_marks_obtained, _ = _auto_grade_answers(db_attempt)
    db_attempt.marksObtained = max(0.0, round(total_marks_obtained, 2))
    db_attempt.submittedAt = db_attempt.submittedAt or now
    db_attempt.status = StudentExamStatus.EXPIRED
    await s.commit()


async def start_exam_attempt(
    attempt_data: StudentExamCreate, user_id: str, session: AsyncSession | None = None
) -> StudentExamResponse:
    student = await get_student_by_user_id(user_id, session=session)
    if not student:
        raise ValueError("Only students can start an exam")
    if not student.schoolId or not student.classId:
        raise ValueError(
            "You must first join a school and class using your class join code and get approved before taking exams."
        )

    async def _do_start(s: AsyncSession):
        exam_stmt = (
            select(Exam)
            .where(Exam.id == attempt_data.examId)
            .options(
                selectinload(Exam.questions),
                selectinload(Exam.teacher),
            )
        )
        exam = (await s.execute(exam_stmt)).scalar_one_or_none()
        if not exam:
            raise ValueError("Exam not found")
        if not exam.isPublished:
            raise ValueError("This exam is not currently published")

        # 1. Check School authorization: Student must belong to same school as exam teacher
        if not exam.teacher or student.schoolId != exam.teacher.schoolId:
            raise ValueError("You are not enrolled in the school offering this exam")

        # 2. Check scheduled date & time: After scheduled time, students can take exams anytime
        now = datetime.now(UTC)
        if exam.scheduledAt:
            scheduled_time = (
                exam.scheduledAt
                if exam.scheduledAt.tzinfo
                else exam.scheduledAt.replace(tzinfo=UTC)
            )
            # Allow start if current time is equal to or past scheduled time (with small grace)
            if now < scheduled_time:
                ist_time = scheduled_time.astimezone(IST)
                raise ValueError(
                    f"This exam is scheduled for {ist_time.strftime('%d %b %Y, %I:%M %p')} IST. "
                    "You can take it any time after the scheduled start time."
                )

        # 3. Check access code if exam is not public
        if not exam.isPublic:
            password_input = (
                (attempt_data.accessPassword or attempt_data.examCode) or ""
            ).strip()
            from app.core.errors import RateLimited
            from app.core.rate_limit import exam_access_failures
            from app.core.security import verify_password_async

            # Bound access-password guessing per (student, exam), shared
            # across workers; checked before the (slow) bcrypt comparison.
            limit_key = f"{student.id}:{exam.id}"
            wait = await exam_access_failures.retry_after(limit_key)
            if wait:
                raise RateLimited(
                    "Too many incorrect access passwords for this exam. "
                    "Please try again later.",
                    retry_after=wait,
                )
            if (
                not password_input
                or not exam.accessPassword
                or not await verify_password_async(
                    password_input, exam.accessPassword
                )
            ):
                await exam_access_failures.hit(limit_key)
                raise ValueError(
                    "This exam requires a valid access password. Please enter the correct password to proceed."
                )

        # Check for existing attempt
        existing_stmt = (
            select(StudentExam)
            .where(StudentExam.studentId == student.id, StudentExam.examId == exam.id)
            .options(*STUDENT_EXAM_OPTIONS)
        )
        existing = (await s.execute(existing_stmt)).scalar_one_or_none()
        if existing:
            resp = StudentExamResponse.model_validate(existing)
            resp.isResultsReleased = (
                existing.exam.isResultsReleased if existing.exam else False
            )
            return resp

        # Released results publish the answer key: the exam is closed.
        if exam.isResultsReleased:
            raise ValueError(
                "Results for this exam have been released, so it is closed to new attempts."
            )

        # Create attempt & answers
        answers_payload = [
            StudentExamAnswer(
                questionId=q.id,
                questionType=q.questionType,
                gradingStatus=GradingStatus.PENDING,
            )
            for q in (exam.questions or [])
        ]

        new_attempt = StudentExam(
            id=generate_uuid(),
            studentId=student.id,
            examId=exam.id,
            status=AttemptStatus.IN_PROGRESS,
            startedAt=datetime.now(UTC),
            answers=answers_payload,
        )
        s.add(new_attempt)
        from sqlalchemy.exc import IntegrityError

        try:
            # Audit row commits atomically with the attempt (no lost events,
            # no audit for attempts that were rolled back). Both rows are
            # inserted by the commit itself, so the unique (student, exam)
            # race still surfaces there and is recovered below.
            await record_audit_event(
                action=AuditAction.EXAM_ATTEMPT_STARTED,
                resource_type=AuditResourceType.EXAM_ATTEMPT,
                resource_id=new_attempt.id,
                metadata={"examId": exam.id, "status": new_attempt.status},
                session=s,
                flush=False,
            )
            await s.commit()
        except IntegrityError:
            await s.rollback()
            existing = (await s.execute(existing_stmt)).scalar_one_or_none()
            if existing:
                resp = StudentExamResponse.model_validate(existing)
                resp.isResultsReleased = (
                    existing.exam.isResultsReleased if existing.exam else False
                )
                return resp
            raise

        res_stmt = (
            select(StudentExam)
            .where(StudentExam.id == new_attempt.id)
            .options(*STUDENT_EXAM_OPTIONS)
        )
        attempt_obj = (await s.execute(res_stmt)).scalar_one()
        resp = StudentExamResponse.model_validate(attempt_obj)
        resp.isResultsReleased = (
            attempt_obj.exam.isResultsReleased if attempt_obj.exam else False
        )
        return resp

    if session:
        return await _do_start(session)
    async with db.get_session() as s:
        return await _do_start(s)


async def get_attempt_by_id(
    attempt_id: str, session: AsyncSession | None = None
) -> StudentExamResponse | None:

    async def _do_get(s: AsyncSession):
        stmt = (
            select(StudentExam)
            .where(StudentExam.id == attempt_id)
            .options(*STUDENT_EXAM_OPTIONS)
        )
        attempt_model = (await s.execute(stmt)).scalar_one_or_none()
        if not attempt_model:
            return None
        resp = StudentExamResponse.model_validate(attempt_model)
        resp.isResultsReleased = (
            attempt_model.exam.isResultsReleased if attempt_model.exam else False
        )
        return resp

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def submit_exam_attempt(
    submit_data: StudentExamSubmit, user_id: str, session: AsyncSession | None = None
) -> StudentExamResponse:
    student = await get_student_by_user_id(user_id, session=session)
    if not student:
        raise ValueError("Only students can submit an exam")
    attempt = await get_attempt_by_id(submit_data.id, session=session)
    if not attempt:
        raise ValueError("Attempt not found")

    if attempt.studentId != student.id:
        raise ValueError("Not authorized to submit this attempt")

    async def _do_submit(s: AsyncSession):
        # Fetch attempt with exam and all questions + options + sections
        attempt_stmt = (
            select(StudentExam)
            .where(StudentExam.id == submit_data.id)
            .with_for_update()
            .options(
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.options),
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.examSection),
                selectinload(StudentExam.exam).selectinload(Exam.sections),
                selectinload(StudentExam.answers).selectinload(
                    StudentExamAnswer.selectedOptions
                ),
            )
        )
        db_attempt = (await s.execute(attempt_stmt)).scalar_one_or_none()
        if not db_attempt:
            raise ValueError("Attempt not found")

        if db_attempt.status in (AttemptStatus.SUBMITTED, AttemptStatus.GRADED):
            raise ValueError("This exam has already been submitted and attempted.")
        if db_attempt.status != AttemptStatus.IN_PROGRESS:
            # EXPIRED (or any non-active) attempts are closed: re-submitting
            # one, e.g. after a teacher extends the duration, must not replace
            # the scored expiry with fresh answers.
            raise ValueError("This attempt is closed and can no longer be submitted.")

        db_answers_by_id = {answer.id: answer for answer in db_attempt.answers or []}
        submitted_answer_ids = {answer.id for answer in submit_data.answers}
        unknown_answer_ids = submitted_answer_ids - db_answers_by_id.keys()
        if unknown_answer_ids:
            raise ValueError(
                "Submission contains answers that do not belong to this attempt"
            )

        for submitted_answer in submit_data.answers:
            db_answer = db_answers_by_id[submitted_answer.id]
            question = next(
                (
                    item
                    for item in (db_attempt.exam.questions or [])
                    if item.id == db_answer.questionId
                ),
                None,
            )
            valid_option_ids = (
                {option.id for option in (question.options or [])}
                if question
                else set()
            )
            selected_option_ids = {
                option.optionId for option in (submitted_answer.selectedOptions or [])
            }
            if not selected_option_ids.issubset(valid_option_ids):
                raise ValueError(
                    "Submission contains options that do not belong to the answer's question"
                )

        exam = db_attempt.exam
        now = datetime.now(UTC)

        # Enforce server-side timing: startedAt + duration + 1 min grace period
        duration_val = getattr(exam, "duration", None)
        if (
            exam
            and isinstance(duration_val, (int, float))
            and duration_val > 0
            and getattr(db_attempt, "startedAt", None)
            and isinstance(db_attempt.startedAt, datetime)
        ):
            started_at = (
                db_attempt.startedAt
                if db_attempt.startedAt.tzinfo
                else db_attempt.startedAt.replace(tzinfo=UTC)
            )
            # 1 minute network latency grace period
            allowed_deadline = (
                started_at
                + timedelta(minutes=float(duration_val))
                + timedelta(minutes=1)
            )
            if now > allowed_deadline:
                # Late payloads are discarded, but the work saved before the
                # deadline is still scored so the attempt can be graded.
                await _expire_and_score_attempt(db_attempt, s, now)
                raise ValueError(
                    "Exam submission time exceeded. The deadline for this exam has passed."
                )

        # Build answers map from submission
        submitted_answers_map = {ans.id: ans for ans in submit_data.answers}

        # Batch delete existing selectedOptions for all submitted answers in a single query
        ans_ids_with_options = [
            ans.id for ans in submit_data.answers if ans.selectedOptions is not None
        ]
        if ans_ids_with_options:
            await s.execute(
                delete(SelectedOption).where(
                    SelectedOption.studentExamAnswerId.in_(ans_ids_with_options)
                )
            )

        for db_ans in db_attempt.answers or []:
            ans = submitted_answers_map.get(db_ans.id)
            if ans:
                if ans.textAnswer is not None:
                    db_ans.textAnswer = ans.textAnswer
                if ans.selectedOptions is not None:
                    db_ans.selectedOptions = [
                        SelectedOption(optionId=o.optionId) for o in ans.selectedOptions
                    ]

        total_marks_obtained, has_pending_subjective = _auto_grade_answers(db_attempt)

        db_attempt.marksObtained = max(0.0, round(total_marks_obtained, 2))
        db_attempt.submittedAt = datetime.now(UTC)
        db_attempt.status = (
            AttemptStatus.SUBMITTED if has_pending_subjective else AttemptStatus.GRADED
        )
        await record_audit_event(
            action=AuditAction.EXAM_SUBMITTED,
            resource_type=AuditResourceType.EXAM_ATTEMPT,
            resource_id=db_attempt.id,
            metadata={
                "examId": db_attempt.examId,
                "marksObtained": db_attempt.marksObtained,
                "status": db_attempt.status,
            },
            session=s,
        )

        await s.commit()

        res_stmt = (
            select(StudentExam)
            .where(StudentExam.id == submit_data.id)
            .options(*STUDENT_EXAM_OPTIONS)
        )
        updated = (await s.execute(res_stmt)).scalar_one()
        resp = StudentExamResponse.model_validate(updated)
        resp.isResultsReleased = (
            updated.exam.isResultsReleased if updated.exam else False
        )
        return resp

    if session:
        return await _do_submit(session)
    async with db.get_session() as s:
        return await _do_submit(s)


async def get_student_exam_history(
    student_id: str, session: AsyncSession | None = None
) -> list[dict]:
    """Get all exam attempts for a student with exam details, scores, and percentages."""

    async def _do_get(s: AsyncSession):
        stmt = (
            select(StudentExam)
            .where(StudentExam.studentId == student_id)
            .options(selectinload(StudentExam.exam))
            .order_by(StudentExam.startedAt.desc())
        )
        results = (await s.execute(stmt)).scalars().all()
        items = []
        for se in results:
            exam = se.exam
            max_marks = exam.maxMarks if exam and exam.maxMarks > 0 else 1
            items.append(
                {
                    "id": se.id,
                    "examId": exam.id if exam else se.examId,
                    "examTitle": exam.name if exam else "Unknown Exam",
                    "examCode": exam.examCode if exam else "",
                    "subject": (
                        exam.subject.value
                        if exam
                        and exam.subject is not None
                        and hasattr(exam.subject, "value")
                        else (exam.subject if exam else None)
                    ),
                    "examType": (
                        exam.type.value
                        if exam and hasattr(exam.type, "value")
                        else (exam.type if exam else "EXAM")
                    ),
                    "scheduledAt": exam.scheduledAt if exam else se.startedAt,
                    "submittedAt": se.submittedAt,
                    "status": (
                        se.status.value
                        if hasattr(se.status, "value")
                        else str(se.status)
                    ),
                    "marksObtained": se.marksObtained,
                    "maxMarks": exam.maxMarks if exam else 0,
                    "percentage": round((se.marksObtained / max_marks) * 100, 2),
                    "isResultsReleased": exam.isResultsReleased if exam else False,
                }
            )
        return items

    if session:
        return await _do_get(session)
    async with db.get_session() as s:
        return await _do_get(s)


async def save_attempt_draft(
    attempt_id: str,
    draft_data: StudentExamDraftUpdate,
    user_id: str,
    session: AsyncSession | None = None,
) -> StudentExamDraftResponse:
    student = await get_student_by_user_id(user_id, session=session)
    if not student:
        raise ValueError("Only students can save drafts")

    async def _do_save(s: AsyncSession) -> StudentExamDraftResponse:
        attempt_stmt = (
            select(StudentExam)
            .where(StudentExam.id == attempt_id)
            .with_for_update()
            .options(
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.options),
                selectinload(StudentExam.exam)
                .selectinload(Exam.questions)
                .selectinload(Question.examSection),
                selectinload(StudentExam.exam).selectinload(Exam.sections),
                selectinload(StudentExam.answers).selectinload(
                    StudentExamAnswer.selectedOptions
                ),
            )
        )
        db_attempt = (await s.execute(attempt_stmt)).scalar_one_or_none()
        if not db_attempt:
            raise ValueError("Attempt not found")

        if db_attempt.studentId != student.id:
            raise ValueError("Not authorized to modify this attempt")

        if db_attempt.status in (AttemptStatus.SUBMITTED, AttemptStatus.GRADED):
            raise ValueError("Cannot modify answers for an already submitted attempt")

        if db_attempt.status == AttemptStatus.EXPIRED:
            raise ValueError("Exam time has expired")

        exam = db_attempt.exam
        now = datetime.now(UTC)

        # Enforce server-side timing
        duration_val = getattr(exam, "duration", None)
        time_remaining: int | None = None
        if (
            exam
            and isinstance(duration_val, (int, float))
            and duration_val > 0
            and getattr(db_attempt, "startedAt", None)
            and isinstance(db_attempt.startedAt, datetime)
        ):
            started_at = (
                db_attempt.startedAt
                if db_attempt.startedAt.tzinfo
                else db_attempt.startedAt.replace(tzinfo=UTC)
            )
            total_duration_secs = float(duration_val) * 60
            elapsed_secs = (now - started_at).total_seconds()
            time_remaining = max(0, int(total_duration_secs - elapsed_secs))

            allowed_deadline = (
                started_at
                + timedelta(minutes=float(duration_val))
                + timedelta(minutes=1)
            )
            if now > allowed_deadline:
                await _expire_and_score_attempt(db_attempt, s, now)
                raise ValueError(
                    "Exam submission time exceeded. The deadline for this exam has passed."
                )

        current_rev = db_attempt.draftRevision or 0

        # Concurrency control: durable server-authoritative revision check
        if draft_data.baseRevision is not None:
            if draft_data.baseRevision != current_rev:
                # Conflict / stale base revision: do not overwrite newer work
                return StudentExamDraftResponse(
                    attemptId=attempt_id,
                    savedCount=0,
                    clientSequence=draft_data.clientSequence,
                    revision=current_rev,
                    applied=False,
                    conflict=True,
                    savedAt=now,
                    timeRemainingSeconds=time_remaining,
                )
        elif draft_data.clientSequence > 0:
            last_seq = await _get_draft_sequence(attempt_id)
            if last_seq >= draft_data.clientSequence:
                # Out-of-order/stale save: reject without overwriting newer state
                return StudentExamDraftResponse(
                    attemptId=attempt_id,
                    savedCount=0,
                    clientSequence=draft_data.clientSequence,
                    revision=current_rev,
                    applied=False,
                    conflict=True,
                    savedAt=now,
                    timeRemainingSeconds=time_remaining,
                )

        questions_by_id = {q.id: q for q in (exam.questions or [])}
        db_answers_by_id = {ans.id: ans for ans in (db_attempt.answers or [])}
        db_answers_by_qid = {ans.questionId: ans for ans in (db_attempt.answers or [])}

        saved_count = 0
        for draft_ans in draft_data.answers:
            if draft_ans.questionId not in questions_by_id:
                raise ValueError(
                    f"Question {draft_ans.questionId} does not belong to this exam"
                )

            question = questions_by_id[draft_ans.questionId]
            valid_option_ids = {opt.id for opt in (question.options or [])}

            if draft_ans.selectedOptions:
                selected_ids = {opt.optionId for opt in draft_ans.selectedOptions}
                if not selected_ids.issubset(valid_option_ids):
                    raise ValueError(
                        f"Invalid option selection for question {draft_ans.questionId}"
                    )

            db_ans = None
            if draft_ans.id:
                if draft_ans.id not in db_answers_by_id:
                    raise ValueError(
                        f"Answer {draft_ans.id} does not belong to this attempt"
                    )
                existing_ans = db_answers_by_id[draft_ans.id]
                if existing_ans.questionId != draft_ans.questionId:
                    raise ValueError(
                        f"Answer ID {draft_ans.id} belongs to question {existing_ans.questionId}, not {draft_ans.questionId}"
                    )
                db_ans = existing_ans
            elif draft_ans.questionId in db_answers_by_qid:
                db_ans = db_answers_by_qid[draft_ans.questionId]

            if not db_ans:
                q_type = getattr(
                    question,
                    "type",
                    getattr(question, "questionType", QuestionType.MULTIPLE_CHOICE),
                )
                db_ans = StudentExamAnswer(
                    studentExamId=db_attempt.id,
                    questionId=draft_ans.questionId,
                    questionType=q_type,
                )
                s.add(db_ans)
                await s.flush()
                db_answers_by_qid[draft_ans.questionId] = db_ans
                db_answers_by_id[db_ans.id] = db_ans

            db_ans.textAnswer = draft_ans.textAnswer
            if draft_ans.selectedOptions is not None:
                await s.execute(
                    delete(SelectedOption).where(
                        SelectedOption.studentExamAnswerId == db_ans.id
                    )
                )
                for opt in draft_ans.selectedOptions:
                    s.add(
                        SelectedOption(
                            studentExamAnswerId=db_ans.id, optionId=opt.optionId
                        )
                    )

            saved_count += 1

        next_rev = current_rev + 1
        db_attempt.draftRevision = next_rev
        db_attempt.updatedAt = now
        await s.commit()

        if draft_data.clientSequence > 0:
            await _set_draft_sequence(attempt_id, draft_data.clientSequence)

        return StudentExamDraftResponse(
            attemptId=attempt_id,
            savedCount=saved_count,
            clientSequence=draft_data.clientSequence,
            revision=next_rev,
            applied=True,
            conflict=False,
            savedAt=now,
            timeRemainingSeconds=time_remaining,
        )

    if session:
        return await _do_save(session)
    async with db.get_session() as s:
        return await _do_save(s)

