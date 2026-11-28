"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Button } from "@/components/ui/button";
import { QuestionBankPicker } from "@/components/question-bank/QuestionBankPicker";

/** Add questions to an exam from the teacher's question bank. */
export default function ExamQuestionBankPage() {
  const { examId } = useParams<{ examId: string }>();
  const router = useRouter();

  return (
    <div className="page-shell">
      <div className="max-w-5xl mx-auto space-y-8">
        <PageHeader
          overline="Question Bank"
          title="Add from question bank"
          subtitle="Reuse questions from your other exams, filtered by difficulty, category and type."
          actions={
            <Link href={`/teacher/exams/${examId}`}>
              <Button variant="ghost">
                <ArrowLeft className="mr-2 h-4 w-4" /> Back to exam
              </Button>
            </Link>
          }
        />
        <QuestionBankPicker examId={examId} onCopied={() => router.push(`/teacher/exams/${examId}`)} />
      </div>
    </div>
  );
}
