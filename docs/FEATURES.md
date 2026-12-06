# Project Goals & Features

Exam Arena is a comprehensive, secure, and AI-powered examination platform designed to serve multiple schools, handle various educational roles, and provide a highly secure environment for conducting online tests.

## 🎯 End Goal & Vision

The primary goal of Exam Arena is to provide a robust, scalable system that allows schools to administer exams (like JEE Mains, NEET, and standard school tests) securely. The platform aims to eliminate cheating through strict proctoring features while greatly reducing teacher workload through AI-driven automated question paper generation and short-answer evaluation.

## 👥 User Roles

1. **System Admin**
   - The overarching administrator of the entire platform.
   - Manages different schools, base configurations, and global settings.
2. **Superadmin (Principals / Management)**
   - Manages an individual school's operations.
   - Oversees teachers, students, and overall statistics for their specific school.
3. **Admin (Teachers)**
   - Creates and manages classes, test papers, and grading.
   - Views and exports student results.
4. **Students**
   - Takes tests tailored for them.
   - Views their own scores and performance analytics securely.

## 🚀 Core Features & To-Do List

### 1. Test Creation & Management
- [x] Support for multiple exam types (JEE Mains, NEET, custom, plus midterm/final/quiz/assignment/mock).
- [x] **Privacy Controls:** Test papers can be marked *Public* or *Private* (private exams require a bcrypt-hashed access password).
- [x] Question bank with categories and difficulty levels (`/api/v1/questions/bank`, reuse across a teacher's or school's exams).
- [ ] AI Question Paper Generation: Teachers can upload a PDF with a question paper and an answer key. The system will automatically parse the document and generate the digital question paper and answer key within the platform.

### 2. Secure Exam Environment (Proctoring)
- [x] **Lockdown Mode:** Tab/window switches are counted; the attempt is auto-submitted at the warning limit (enforced client- and server-side).
- [ ] **Live Monitoring:** Camera and microphone tracking to detect suspicious activities.
- [x] Full-screen enforcement and disabling of copy/cut/paste/drop and common shortcuts.

### 3. Automated Grading & AI Evaluation
- [x] Automatic calculation of scores for Multiple Choice and standard questions.
- [ ] **AI Short-Answer Evaluation:** Integration of AI models to contextually evaluate and score subjective/short-answer questions.
- [x] Result calculation, score breakdown, and negative marking (exam, section and per-question deductions).

### 4. Reporting & Analytics
- [x] Analytics dashboard for students to view their performance.
- [x] Dashboard for teachers to monitor aggregate class performance.
- [x] Question-by-question breakdown per exam: answered/skipped, correct rate, mean score, most-picked wrong answer.
- [x] Student result review with written answers, teacher feedback and All / Mistakes / Not answered filters.
- [x] Exam screen keyboard shortcuts: A-H choose an option, arrow keys move, R marks for review; students can turn them off (WCAG 2.1.4).
- [x] **Result Exporting:** Teachers can export exam results to Excel and PDF (DOCX not implemented).

### 5. Multi-Tenant Architecture
- [x] School segregation handling so multiple schools can use the platform securely and independently.
- [x] Class and batch management within each school.
