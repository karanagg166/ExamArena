import { test, expect, type Page, type Route } from '@playwright/test';

/**
 * End-to-end user journeys against a mocked backend (page.route). Each
 * journey starts at the real login form so auth store + role routing are
 * exercised, then walks the UI the way a user would.
 */

type Json = Record<string, unknown> | unknown[];

function json(route: Route, body: Json, status = 200) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
}

async function mockBackendReady(page: Page) {
  await page.route(/.*\/(api\/)?(health|ready)(\/.*)?$/, (route) => json(route, { status: 'ready' }));
}

async function loginAs(page: Page, user: Record<string, unknown>) {
  let signedIn = false;
  await page.route('**/api/v1/auth/login', (route) => {
    signedIn = true;
    return json(route, user);
  });
  await page.route('**/api/v1/auth/me', (route) =>
    signedIn ? json(route, user) : json(route, { detail: 'Not authenticated' }, 401),
  );
  await page.goto('/login');
  await page.getByLabel('Email Address').fill(String(user.email));
  await page.getByLabel('Password', { exact: true }).fill('Secret123!');
  await page.getByRole('button', { name: /sign in/i }).click();
}

const student = {
  id: 'usr_stu_j', name: 'Journey Student', email: 'student.j@examarena.test', role: 'STUDENT',
  createdAt: '2026-01-01T00:00:00Z', updatedAt: '2026-01-01T00:00:00Z',
};
const teacher = {
  id: 'usr_tch_j', name: 'Journey Teacher', email: 'teacher.j@examarena.test', role: 'TEACHER',
  createdAt: '2026-01-01T00:00:00Z', updatedAt: '2026-01-01T00:00:00Z',
};
const school = { id: 'sch_j', name: 'Journey High', schoolCode: 'JH01', city: 'Pune', state: 'MH', country: 'India' };

test.describe('Journeys', () => {
  test('J1: student logs in, takes an exam, submits and sees the result', async ({ page }) => {
    await mockBackendReady(page);
    const question = {
      id: 'q-j1', questionNumber: 1, text: 'Which data structure is FIFO?', questionType: 'MULTIPLE_CHOICE',
      marks: 4, section: 'Section A',
      options: [
        { id: 'o-stack', optionNumber: 1, text: 'Stack' },
        { id: 'o-queue', optionNumber: 2, text: 'Queue' },
      ],
    };
    const exam = {
      id: 'exam-j1', name: 'Data Structures Quiz', description: 'Basics', type: 'QUIZ', duration: 30, maxMarks: 4,
      scheduledAt: '2026-01-01T00:00:00Z', isPublished: true, isPublic: true, isResultsReleased: false,
      negativeMarking: false, negativeMarks: 0, questions: [question], examCode: 'DSQ',
      teacher: { id: 't1', user: { name: 'Ms. Rao' } },
    };
    let phase: 'not-started' | 'in-progress' | 'submitted' = 'not-started';
    const attempt = () => ({
      id: 'att-j1', examId: 'exam-j1', studentId: 'stu-j1',
      status: phase === 'submitted' ? 'SUBMITTED' : 'IN_PROGRESS',
      startedAt: new Date().toISOString(), draftRevision: 0, warningCount: 0, isResultsReleased: false,
      marksObtained: null,
      answers: [{ id: 'ans-j1', studentExamId: 'att-j1', questionId: 'q-j1', questionType: 'MULTIPLE_CHOICE',
        selectedOptions: [], createdAt: '', updatedAt: '' }],
    });

    await page.route('**/api/v1/exams/student**', (route) =>
      json(route, [{
        ...exam,
        studentStatus: phase === 'submitted' ? 'SUBMITTED' : phase === 'in-progress' ? 'IN_PROGRESS' : 'NOT_ATTEMPTED',
        attemptId: phase === 'not-started' ? null : 'att-j1',
      }]),
    );
    await page.route('**/api/v1/exams/exam-j1', (route) => json(route, exam));
    await page.route('**/api/v1/attempts/start', (route) => {
      phase = 'in-progress';
      return json(route, attempt());
    });
    await page.route('**/api/v1/attempts/att-j1', (route) => json(route, attempt()));
    await page.route('**/api/v1/attempts/att-j1/draft', (route) =>
      json(route, { attemptId: 'att-j1', savedCount: 1, clientSequence: 1, revision: 1, applied: true,
        conflict: false, savedAt: new Date().toISOString() }),
    );
    await page.route('**/api/v1/attempts/att-j1/proctoring-violation', (route) => json(route, { warningCount: 0 }));
    let submitBody: { id: string; answers: { id: string; selectedOptions?: { optionId: string }[] }[] } | null = null;
    await page.route('**/api/v1/attempts/submit', (route) => {
      submitBody = route.request().postDataJSON();
      phase = 'submitted';
      return json(route, attempt());
    });

    await loginAs(page, student);
    await expect(page).toHaveURL(/\/student$/);

    await page.goto('/student/exams');
    await page.getByText('Data Structures Quiz').first().click();
    await expect(page).toHaveURL(/\/student\/exams\/exam-j1\/start/);

    await page.locator('button[role="checkbox"]').first().click();
    await page.getByRole('button', { name: /begin exam/i }).click();
    await expect(page).toHaveURL(/\/student\/exams\/exam-j1\/attempt/);

    await expect(page.getByText('Which data structure is FIFO?')).toBeVisible();
    await page.locator('label').filter({ hasText: 'Queue' }).click();
    await expect(page.getByText('Draft saved')).toBeVisible();

    await page.getByRole('button', { name: /submit exam/i }).click();
    const confirm = page.getByRole('button', { name: /submit anyway/i });
    if (await confirm.isVisible().catch(() => false)) await confirm.click();

    await expect(page).toHaveURL(/\/student\/exams\/exam-j1\/result/);
    await expect(page.getByRole('heading', { name: /exam submitted successfully/i })).toBeVisible();
    expect(submitBody).not.toBeNull();
    expect(submitBody!.id).toBe('att-j1');
    expect(submitBody!.answers).toEqual([
      expect.objectContaining({ id: 'ans-j1', selectedOptions: [{ optionId: 'o-queue' }] }),
    ]);
  });

  test('J2: teacher creates an exam with a question', async ({ page }) => {
    await mockBackendReady(page);
    await page.route('**/api/v1/schools/me', (route) => json(route, school));
    await page.route('**/api/v1/teachers/me', (route) => json(route, { id: 'tch-j', schoolId: 'sch_j', teaches: [] }));
    let created: Record<string, unknown> | null = null;
    await page.route('**/api/v1/exams', (route) => {
      if (route.request().method() === 'POST') {
        created = route.request().postDataJSON();
        return json(route, { ...created, id: 'exam-new', examCode: 'NEW1' }, 201);
      }
      return json(route, created ? [{ ...created, id: 'exam-new', examCode: 'NEW1', createdAt: '', updatedAt: '' }] : []);
    });

    await loginAs(page, teacher);
    await expect(page).toHaveURL(/\/teacher$/);

    await page.goto('/teacher/exams/create');
    await page.getByLabel(/exam title/i).fill('Physics Unit Test');
    await page.getByLabel(/short description/i).fill('Motion and forces');
    await page.getByLabel(/scheduled start date/i).fill('2026-12-01T10:00');

    await page.getByRole('button', { name: /add first question to section a/i }).click();
    await page.getByPlaceholder('Type your question here...').fill('What is the SI unit of force?');
    const optionInputs = page.getByPlaceholder(/^Option \d+$/);
    const count = await optionInputs.count();
    const answers = ['Newton', 'Joule', 'Watt', 'Pascal', 'Volt', 'Ohm'];
    for (let i = 0; i < count; i++) await optionInputs.nth(i).fill(answers[i]);
    await page.getByTitle('Mark as correct').first().click();
    await page.getByLabel('Difficulty').selectOption('EASY');
    await page.getByLabel(/category \/ topic/i).fill('Dynamics');

    await page.getByRole('button', { name: /^save exam$/i }).click();
    await expect(page).toHaveURL(/\/teacher\/exams$/);

    expect(created).not.toBeNull();
    const body = created as unknown as {
      name: string; maxMarks: number;
      questions: { text: string; difficulty: string; category: string; options: { text: string; isCorrect: boolean }[] }[];
    };
    expect(body.name).toBe('Physics Unit Test');
    expect(body.questions).toHaveLength(1);
    expect(body.questions[0]).toMatchObject({ text: 'What is the SI unit of force?', difficulty: 'EASY', category: 'Dynamics' });
    expect(body.questions[0].options[0]).toMatchObject({ text: 'Newton', isCorrect: true });
    expect(body.maxMarks).toBeGreaterThan(0);
  });

  test('J3: teacher grades a subjective answer from the results page', async ({ page }) => {
    await mockBackendReady(page);
    const exam = {
      id: 'exam-g1', name: 'English Essay', description: 'd', type: 'ASSIGNMENT', duration: 60, maxMarks: 10,
      scheduledAt: '2026-01-01T00:00:00Z', isPublished: true, isPublic: true, isResultsReleased: false,
      negativeMarking: false, negativeMarks: 0, examCode: 'ENG',
      questions: [{ id: 'q-essay', questionNumber: 1, text: 'Describe your hometown', questionType: 'ESSAY', marks: 10 }],
    };
    let graded = false;
    await page.route('**/api/v1/exams/exam-g1', (route) => json(route, exam));
    await page.route('**/api/v1/exams/exam-g1/results', (route) =>
      json(route, [{
        rank: 1, attemptId: 'att-g1', studentId: 'stu-g1', studentName: 'Riya Sen', rollNo: '07',
        marksObtained: graded ? 8 : 0, maxMarks: 10, percentage: graded ? 80 : 0,
        status: graded ? 'GRADED' : 'SUBMITTED', warningCount: 0, hasPendingGrading: !graded,
        startedAt: '2026-01-01T00:00:00Z', submittedAt: '2026-01-01T00:30:00Z',
      }]),
    );
    await page.route('**/api/v1/exams/exam-g1/grading/summary', (route) =>
      json(route, { examId: 'exam-g1', totalSubjectiveAnswers: 1, pending: graded ? 0 : 1, aiSuggestionsReady: 0, teacherGraded: graded ? 1 : 0 }),
    );
    await page.route('**/api/v1/attempts/att-g1', (route) =>
      json(route, {
        id: 'att-g1', examId: 'exam-g1', studentId: 'stu-g1', status: 'SUBMITTED', isResultsReleased: false,
        marksObtained: 0, startedAt: '2026-01-01T00:00:00Z', submittedAt: '2026-01-01T00:30:00Z',
        answers: [{ id: 'ans-essay', studentExamId: 'att-g1', questionId: 'q-essay', questionType: 'ESSAY',
          gradingStatus: 'PENDING', isCorrect: null, marksAwarded: null, feedback: null,
          textAnswer: 'My hometown is by the sea.', selectedOptions: [], createdAt: '', updatedAt: '' }],
      }),
    );
    const grade = {
      answerId: 'ans-essay', studentExamId: 'att-g1', questionId: 'q-essay', marksAwarded: 8, maxMarks: 10,
      feedback: 'Vivid detail', gradingStatus: 'MANUALLY_GRADED', gradedBy: 'tch', gradedAt: null, isCorrect: 'PARTIALLY_CORRECT',
    };
    await page.route('**/api/v1/student-answers/ans-essay', (route) =>
      json(route, {
        id: 'ans-essay', studentExamId: 'att-g1', questionId: 'q-essay', questionType: 'ESSAY', questionNumber: 1,
        questionText: 'Describe your hometown', maxMarks: 10, studentAnswer: 'My hometown is by the sea.',
        referenceAnswer: null, gradingRubric: null, explanation: null, aiProposal: null,
        finalGrade: graded ? grade : null,
      }),
    );
    let gradeBody: { marks: number; feedback: string } | null = null;
    await page.route('**/api/v1/student-answers/ans-essay/grade', (route) => {
      gradeBody = route.request().postDataJSON();
      graded = true;
      return json(route, grade);
    });

    await loginAs(page, teacher);
    await expect(page).toHaveURL(/\/teacher$/);

    await page.goto('/teacher/exams/exam-g1/results');
    await expect(page.getByText('Riya Sen')).toBeVisible();
    await expect(page.getByText('Grading pending')).toBeVisible();
    await page.getByRole('button', { name: /review answers/i }).click();
    await expect(page).toHaveURL(/\/teacher\/exams\/exam-g1\/results\/att-g1/);

    await expect(page.getByText('My hometown is by the sea.').first()).toBeVisible();
    await page.getByRole('button', { name: 'Grade Manually' }).click();
    await page.getByLabel(/marks \/ 10/i).fill('8');
    await page.getByLabel('Feedback').fill('Vivid detail');
    await page.getByRole('button', { name: 'Save Grade' }).click();

    await expect(page.getByText('Final Grade')).toBeVisible();
    expect(gradeBody).toEqual({ marks: 8, feedback: 'Vivid detail' });
  });

  test('J4: time-up after the deadline lands on the result page, not an error loop', async ({ page }) => {
    await mockBackendReady(page);
    await page.route('**/api/v1/auth/me', (route) => json(route, student));
    const exam = {
      id: 'exam-t1', name: 'Timed Quiz', description: 'd', type: 'QUIZ', duration: 30, maxMarks: 2,
      scheduledAt: '2026-01-01T00:00:00Z', isPublished: true, isPublic: true, isResultsReleased: false,
      questions: [{ id: 'q-t1', questionNumber: 1, text: 'Pick one', questionType: 'MULTIPLE_CHOICE', marks: 2,
        section: 'Section A', options: [{ id: 'o1', optionNumber: 1, text: 'A' }, { id: 'o2', optionNumber: 2, text: 'B' }] }],
    };
    let closed = false;
    // Started two hours ago: the 30-minute window is long gone.
    const startedAt = new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString();
    const attempt = () => ({
      id: 'att-t1', examId: 'exam-t1', studentId: 'stu', status: closed ? 'EXPIRED' : 'IN_PROGRESS', startedAt,
      draftRevision: 0, warningCount: 0, isResultsReleased: false, marksObtained: null,
      answers: [{ id: 'ans-t1', questionId: 'q-t1', questionType: 'MULTIPLE_CHOICE', selectedOptions: [] }],
    });
    await page.route('**/api/v1/exams/exam-t1', (route) => json(route, exam));
    await page.route('**/api/v1/exams/student**', (route) =>
      json(route, [{ ...exam, studentStatus: closed ? 'EXPIRED' : 'NOT_ATTEMPTED', attemptId: closed ? 'att-t1' : null }]),
    );
    await page.route('**/api/v1/attempts/start', (route) => json(route, attempt()));
    await page.route('**/api/v1/attempts/att-t1', (route) => json(route, attempt()));
    let submits = 0;
    await page.route('**/api/v1/attempts/submit', (route) => {
      submits += 1;
      closed = true;
      return json(route, { detail: 'Exam submission time exceeded. The deadline for this exam has passed.' }, 400);
    });

    await page.goto('/student/exams/exam-t1/start');
    await page.locator('button[role="checkbox"]').first().click();
    await page.getByRole('button', { name: /begin exam/i }).click();

    await expect(page).toHaveURL(/\/student\/exams\/exam-t1\/result/);
    await expect(page.getByRole('heading', { name: /exam time expired/i })).toBeVisible();
    expect(submits).toBe(1);
  });
});
