# ExamArena — Product

> Inferred from the repository and the redesign brief (no live interview was possible; the work ran as a delegated agent). Every fact below is marked **[repo]** (read from code/docs) or **[brief]** (from the owner's redesign request).

## What it is

A multi-school online examination platform. Schools run their exams on it end to end: principals set up the school and classes, teachers build and grade exams, students sit them under light proctoring. **[repo]**

## Users and their scene

- **Students (13–18+)** take timed exams on a laptop or phone, often at home or in a school lab, under time pressure and with webcam/tab-switch proctoring running. The attempt screen is the moment that matters most: they need to know the time left, whether their answers are saved, and where they are in the paper, without anything else competing for attention. **[repo] [brief]**
- **Teachers** build exams (sections, question bank, imports from files, AI-drafted questions), publish to classes, grade subjective answers with rubric help, and read results. Long desk sessions; dense, repeated work. **[repo]**
- **Principals** create or join a school, approve teachers, manage classes, and read school-wide results. **[repo]**
- **Admins** create schools. **[repo]**

## Capabilities that must stay true

- Role-scoped routes: `/student/*`, `/teacher/*`, `/principal/*`, shared `/exams`, `/schools`, `/teachers`, `/students`, `/chat`, `/course-materials`, `/profile`. **[repo]**
- Attempt engine with autosave, question palette, mark-for-review, negative marking, sections, server-side auto-submit when the proctoring warning limit is reached. **[repo]**
- AI layer: question generator, grading proposals, tutor/assistant panel, proctoring summaries, course-material Q&A. All AI output is a draft a human reviews. **[repo]**
- Exports (PDF/CSV) of results; analytics for students, classes and the school. **[repo]**

## Voice

Plain, specific, calm. Speaks like a good exam invigilator: firm about rules, kind to the person. No hype, no invented numbers, testimonials or customer logos. **[brief]**

## Constraints

- Web, responsive (phone through desktop); light and dark themes. **[repo] [brief]**
- Accessibility: WCAG AA contrast, keyboard operable attempt flow, visible focus, `prefers-reduced-motion` respected. **[brief]**
- Lighthouse: accessibility, best practices and SEO at 100; performance ≥ 95 where feasible. **[brief]**
- Behaviour and API contracts are fixed; visual and copy work only. **[brief]**

## Open decisions

- No logo or brand assets exist beyond the name "ExamArena". **[repo]**
