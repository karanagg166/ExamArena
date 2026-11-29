-- Question bank metadata and per-question negative marking (additive, nullable)
ALTER TABLE "Question" ADD COLUMN IF NOT EXISTS "negativeMarks" DOUBLE PRECISION;
ALTER TABLE "Question" ADD COLUMN IF NOT EXISTS "difficulty" TEXT;
ALTER TABLE "Question" ADD COLUMN IF NOT EXISTS "category" TEXT;
CREATE INDEX IF NOT EXISTS "question_difficulty_idx" ON "Question"("difficulty");
CREATE INDEX IF NOT EXISTS "question_category_idx" ON "Question"("category");
