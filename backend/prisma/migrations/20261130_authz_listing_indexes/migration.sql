-- Indexes justified by EXPLAIN ANALYZE on a seeded copy (40k students,
-- 80k attempts, 800k answers); see docs/architecture/LLD.md "Index review".
-- Additive and idempotent. For large production tables run each statement
-- as CREATE INDEX CONCURRENTLY outside a transaction instead.
CREATE INDEX IF NOT EXISTS "student_schoolid_rollno_id_idx" ON "Student"("schoolId", "rollNo", "id");
CREATE INDEX IF NOT EXISTS "studentexam_studentid_submittedat_idx" ON "StudentExam"("studentId", "submittedAt");
CREATE INDEX IF NOT EXISTS "teacher_schoolid_idx" ON "Teacher"("schoolId");
CREATE INDEX IF NOT EXISTS "school_createdby_idx" ON "School"("createdBy");
