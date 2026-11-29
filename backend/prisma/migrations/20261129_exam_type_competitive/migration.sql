-- Competitive exam formats. ALTER TYPE ... ADD VALUE cannot run inside a
-- transaction block on older PostgreSQL, so each value is its own statement.
ALTER TYPE "ExamType" ADD VALUE IF NOT EXISTS 'JEE_MAINS';
ALTER TYPE "ExamType" ADD VALUE IF NOT EXISTS 'NEET';
ALTER TYPE "ExamType" ADD VALUE IF NOT EXISTS 'CUSTOM';
