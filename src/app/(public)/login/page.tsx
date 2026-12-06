"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import Link from "next/link";
import axios from "axios";
import { api } from "@/lib/axios";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FormMessage } from "@/components/ui/form-message";
import { Spinner } from "@/components/ui/loading";
import { AuthShell, GuideList } from "@/components/auth/AuthShell";

import { validateEmailField } from "@/lib/utils";
import { roleHomePath } from "@/lib/auth-routing";
import { useAuthStore } from "@/stores/useAuthStore";

const who = [
  { term: "Students", detail: "Use the email you signed up with. Exams set for your class appear on your home page." },
  { term: "Teachers", detail: "Your exams, classes and marking queue are waiting where you left them." },
  { term: "Principals", detail: "Teacher approvals, classes and results for your whole school." },
];

const LoginPage = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [touched, setTouched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  const emailError = validateEmailField(email, true);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setTouched(true);

    if (emailError) {
      setError("That email address doesn’t look right. Check it and try again.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await api.post("/api/v1/auth/login", { email, password });

      if (response.status === 200 && response.data?.role) {
        // Hand the authenticated user to the auth store first: otherwise a
        // store left "initialized, anonymous" (e.g. after a redirect to
        // /login or a logout) makes the role guard bounce straight back here.
        useAuthStore.getState().setUser(response.data);
        router.push(roleHomePath(response.data.role));
      } else {
        setError("That email and password don’t match. Check both and try again.");
      }
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        setError(loginErrorMessage(err.response?.status, err.response?.data?.detail));
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("We couldn’t sign you in just now. Try again in a moment.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Sign in"
      description="Welcome back. Sign in to get to your exams."
      aside={
        <>
          <h2 className="mb-4 text-sm font-semibold text-foreground">Who signs in here</h2>
          <GuideList items={who} />
        </>
      }
      footer={
        <p>
          New to ExamArena?{" "}
          <Link href="/signup" className="font-semibold text-primary underline-offset-4 hover:underline">
            Create an account
          </Link>
        </p>
      }
    >
      <FormMessage message={error} type="error" className="mb-6" />

      <form onSubmit={handleLogin} className="space-y-5">
        <div className="space-y-1.5">
          <Label htmlFor="email">Email Address</Label>
          <Input
            type="email"
            id="email"
            autoComplete="email"
            inputMode="email"
            placeholder="name@school.edu"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={touched || email ? emailError : undefined}
            className="h-11"
            required
          />
        </div>

        <div className="space-y-1.5">
          <div className="flex items-baseline justify-between">
            <Label htmlFor="password">Password</Label>
            <Link href="/forgot-password" className="text-[0.8125rem] text-primary underline-offset-4 hover:underline">
              Forgot password?
            </Link>
          </div>
          <div className="relative">
            <Input
              type={showPassword ? "text" : "password"}
              id="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="h-11 pr-11"
              required
            />
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              className="absolute right-0 top-0 flex h-11 w-11 items-center justify-center rounded-md text-muted-foreground transition-colors hover:text-foreground"
              aria-label={showPassword ? "Hide password" : "Show password"}
              aria-pressed={showPassword}
            >
              {showPassword ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
            </button>
          </div>
        </div>

        <Button type="submit" size="lg" disabled={loading} className="w-full">
          {loading ? (
            <>
              <Spinner className="h-4 w-4 border-primary-foreground/40 border-t-primary-foreground" label="Signing in" />
              Signing in
            </>
          ) : (
            "Sign in"
          )}
        </Button>
      </form>
    </AuthShell>
  );
};

export default LoginPage;

/** FastAPI sends `detail` as a string for auth errors but as a list for 422s. */
function loginErrorMessage(status: number | undefined, detail: unknown): string {
  if (status === undefined) {
    return "We couldn’t reach the exam server. Check your connection and try again.";
  }
  if (typeof detail === "string" && detail.trim()) return detail;
  if (status === 422) return "That email address doesn’t look right. Check it and try again.";
  return "That email and password don’t match. Check both and try again.";
}
