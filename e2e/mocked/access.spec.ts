import { test, expect, type Page, type Route } from '@playwright/test';

function json(route: Route, body: unknown, status = 200) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
}

async function signedInAs(page: Page, user: Record<string, unknown>) {
  await page.route(/.*\/(api\/)?(health|ready)(\/.*)?$/, (route) => json(route, { status: 'ready' }));
  await page.route('**/api/v1/auth/me', (route) => json(route, user));
}

test.describe('Access rules', () => {
  test('A1: a principal can open the exam builder linked from their sidebar', async ({ page }) => {
    await signedInAs(page, { id: 'p1', name: 'Principal P', email: 'p@x.test', role: 'PRINCIPAL' });
    await page.route('**/api/v1/schools/me', (route) => json(route, { id: 'sch1', name: 'Hill School' }));
    await page.goto('/teacher/exams/create');
    // regression: the teacher-only guard bounced principals to /dashboard
    await expect(page.getByRole('heading', { name: /create new exam/i })).toBeVisible();
    await expect(page).toHaveURL(/\/teacher\/exams\/create/);
  });

  test('A2: a student must enter the access password for a private exam', async ({ page }) => {
    await signedInAs(page, { id: 's1', name: 'Student S', email: 's@x.test', role: 'STUDENT' });
    const exam = {
      id: 'exam-p', name: 'Private Olympiad', description: 'd', type: 'CUSTOM', duration: 30, maxMarks: 5,
      scheduledAt: '2026-01-01T00:00:00Z', isPublished: true, isPublic: false, hasAccessPassword: true,
      isResultsReleased: false, questions: [],
    };
    await page.route('**/api/v1/exams/exam-p', (route) => json(route, exam));
    await page.route('**/api/v1/exams/student**', (route) =>
      json(route, [{ ...exam, studentStatus: 'NOT_ATTEMPTED', attemptId: null }]),
    );
    const startBodies: Record<string, unknown>[] = [];
    await page.route('**/api/v1/attempts/start', (route) => {
      startBodies.push(route.request().postDataJSON());
      return json(route, { detail: 'This exam requires a valid access password. Please enter the correct password to proceed.' }, 400);
    });

    await page.goto('/student/exams/exam-p/start');
    await expect(page.getByText(/code-protected exam/i)).toBeVisible();
    await page.locator('button[role="checkbox"]').first().click();

    await page.getByRole('button', { name: /begin exam/i }).click();
    await expect(page.getByText(/enter the secret exam code/i)).toBeVisible();
    expect(startBodies).toHaveLength(0);

    await page.getByLabel(/enter exam access password/i).fill('wrong-pass');
    await page.getByRole('button', { name: /begin exam/i }).click();
    await expect(page.getByText(/requires a valid access password/i)).toBeVisible();
    expect(startBodies[0]).toMatchObject({ examId: 'exam-p', accessPassword: 'wrong-pass' });
  });
});
