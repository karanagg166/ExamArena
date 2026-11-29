import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AuthShell, GuideList } from "@/components/auth/AuthShell";

export default function ForgotPasswordPage() {
  return (
    <AuthShell
      title="Reset your password"
      description="We can’t send reset emails yet, so a person at your school will do it for you."
    >
      <GuideList
        items={[
          { term: "Students", detail: "Ask your class teacher or the school office." },
          { term: "Teachers", detail: "Ask your principal." },
          { term: "Principals", detail: "Contact the ExamArena administrator for your school." },
        ]}
      />
      <p className="mt-6 text-sm text-muted-foreground">
        Once it has been reset, sign in with the new password and change it from your profile.
      </p>
      <Button asChild variant="outline" className="mt-8">
        <Link href="/login">
          <ArrowLeft aria-hidden="true" />
          Back to sign in
        </Link>
      </Button>
    </AuthShell>
  );
}
