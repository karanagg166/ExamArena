"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { AuthShell } from "@/components/auth/AuthShell";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useJoinRequestStore } from "@/stores";

export default function SignupStudentPage() {
  const router = useRouter();
  const { joinByCode, loading, error } = useJoinRequestStore();
  const [joinCode, setJoinCode] = useState("");

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    const result = await joinByCode(joinCode.trim().toUpperCase());
    if (!result.success) {
      toast.error(result.error ?? "Unable to submit the join request.");
      return;
    }
    toast.success("Join request sent to your class teacher.");
    router.push("/student/profile");
  };

  return (
    <AuthShell
      title="Join your class"
      description="Step 2 of 2. Enter the code your teacher shared. They review the request, then your school assigns your roll number."
      aside={
        <>
          <h2 className="mb-3 text-sm font-semibold text-foreground">Don’t have a code?</h2>
          <p className="text-sm leading-relaxed text-muted-foreground">
            Ask your class teacher. Each class has its own 8-character code, shown on the teacher’s class page.
            You can also do this later from your profile.
          </p>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="space-y-1.5">
          <Label htmlFor="join-code">Class join code</Label>
          <Input
            id="join-code"
            value={joinCode}
            onChange={(event) => setJoinCode(event.target.value.toUpperCase())}
            placeholder="8F2KQ9XA"
            autoCapitalize="characters"
            autoComplete="off"
            className="h-11 font-mono text-base tracking-[0.2em]"
            required
          />
          {error && <p className="text-sm text-destructive" role="alert">{error}</p>}
        </div>
        <Button type="submit" size="lg" className="w-full" disabled={loading || !joinCode.trim()}>
          {loading ? "Sending request…" : "Send join request"}
        </Button>
      </form>
    </AuthShell>
  );
}
