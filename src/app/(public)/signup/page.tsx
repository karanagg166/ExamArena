"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import axios from "axios";
import { api } from "@/lib/axios";
import { SignUpForm } from "@/types/user";
import { useAuthStore } from "@/stores";
import { toast } from "sonner";
import { Eye, EyeOff, ArrowRight } from "lucide-react";
import { AuthShell } from "@/components/auth/AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FormMessage } from "@/components/ui/form-message";
import { Spinner } from "@/components/ui/loading";
import { IndiaStateCitySelect } from "@/components/ui/IndiaStateCitySelect";
import {
  sanitizePincode,
  sanitizePhoneNo,
  sanitizeAlpha,
  blockNonDigits,
  blockNonPhone,
  blockNonAlpha,
  validateEmailField,
  validatePhoneField,
  validatePincodeField,
  validateNameField,
} from "@/lib/utils";

type ValidationError = {
  msg: string;
};

const SignUpPage = () => {
  const router = useRouter();
  const { fetchMe } = useAuthStore();
  const [form, setForm] = useState<SignUpForm>({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    phoneNo: "",
    dateOfBirth: "",
    role: "STUDENT",
    pincode: "",
    city: "",
    state: "",
    country: "India",
  });

  const [touched, setTouched] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const getFieldErrors = () => {
    return {
      name: validateNameField(form.name, "Full Name", true),
      email: validateEmailField(form.email, true),
      password:
        form.password && form.password.length < 6
          ? "Password must be at least 6 characters"
          : !form.password
          ? "Password is required"
          : undefined,
      confirmPassword:
        form.confirmPassword && form.password !== form.confirmPassword
          ? "Passwords do not match"
          : undefined,
      phoneNo: validatePhoneField(form.phoneNo, false),
      pincode: validatePincodeField(form.pincode, false),
    };
  };

  const fieldErrors = getFieldErrors();

  const handleChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>,
  ) => {
    const { name, value } = e.target;
    let sanitizedValue = value;
    if (name === "pincode") {
      sanitizedValue = sanitizePincode(value);
    } else if (name === "phoneNo") {
      sanitizedValue = sanitizePhoneNo(value);
    } else if (name === "name") {
      sanitizedValue = sanitizeAlpha(value);
    }
    setForm((prev) => ({
      ...prev,
      [name]: sanitizedValue,
    }));
  };

  const onSubmit = async () => {
    if (loading) return;
    setTouched(true);

    const currentErrors = getFieldErrors();
    if (Object.values(currentErrors).some(Boolean)) {
      const message = "Please fix invalid fields before submitting.";
      setError(message);
      toast.error(message);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const { confirmPassword, ...payload } = form;
      void confirmPassword;

      const formattedPayload = {
        ...payload,
        dateOfBirth: form.dateOfBirth
          ? new Date(form.dateOfBirth).toISOString()
          : new Date("2000-01-01T00:00:00Z").toISOString(),
      };

      const data = await api.post("/api/v1/auth/signup", formattedPayload);
      console.log("Signup response:", data);

      setSuccess(true);
      toast.success("Account created successfully");
      await fetchMe();
      router.push(`/signup/${form.role.toLowerCase()}`);
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const detail = err.response?.data?.detail;
        if (Array.isArray(detail)) {
          const messages = detail
            .filter(
              (item): item is ValidationError =>
                typeof item === "object" &&
                item !== null &&
                "msg" in item &&
                typeof (item as { msg?: unknown }).msg === "string",
            )
            .map((errObj) => errObj.msg);
          const message = messages.length
            ? messages.join(", ")
            : "Validation failed";
          setError(message);
          toast.error(message);
        } else if (typeof detail === "string") {
          setError(detail);
          toast.error(detail);
        } else {
          const message = "Something went wrong during signup.";
          setError(message);
          toast.error(message);
        }
      } else {
        const message = "Unexpected error occurred";
        setError(message);
        toast.error(message);
      }
    } finally {
      setLoading(false);
    }
  };

  const passwordToggle = (shown: boolean, toggle: () => void, label: string) => (
    <button
      type="button"
      onClick={toggle}
      aria-label={shown ? `Hide ${label}` : `Show ${label}`}
      aria-pressed={shown}
      className="absolute right-0 top-0 z-10 flex h-10 w-10 items-center justify-center rounded-md text-muted-foreground transition-colors hover:text-foreground"
    >
      {shown ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
    </button>
  );

  return (
    <AuthShell
      wide
      title="Create your account"
      description="Step 1 of 2. Tell us who you are; you’ll set up your school or class next."
      footer={
        <p>
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-primary underline-offset-4 hover:underline">
            Sign in
          </Link>
        </p>
      }
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit();
        }}
        className="space-y-8"
      >
        <FormMessage message={error} type="error" />
        <FormMessage message={success ? "Your account is ready. Taking you to the next step…" : ""} type="success" />

        <fieldset className="space-y-3">
          <legend className="mb-3 text-sm font-semibold text-foreground">I am a</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {[
              { value: "STUDENT", title: "Student", hint: "I sit exams set by my teachers." },
              { value: "TEACHER", title: "Teacher", hint: "I set and mark exams. Principals start here too." },
            ].map((r) => (
              <label
                key={r.value}
                className={`flex cursor-pointer items-start gap-3 rounded-md border p-4 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-ring ${
                  form.role === r.value ? "border-primary bg-accent" : "border-border bg-card hover:border-input"
                }`}
              >
                <input
                  type="radio"
                  name="role"
                  value={r.value}
                  checked={form.role === r.value}
                  onChange={handleChange}
                  className="mt-1 h-4 w-4 focus-visible:outline-none"
                />
                <span>
                  <span className="block text-[0.9375rem] font-semibold text-foreground">{r.title}</span>
                  <span className="block text-sm text-muted-foreground">{r.hint}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset className="space-y-5">
          <legend className="mb-3 text-sm font-semibold text-foreground">About you</legend>
          <div className="space-y-1.5">
            <Label htmlFor="signup-name">Full name</Label>
            <Input
              id="signup-name"
              name="name"
              autoComplete="name"
              value={form.name}
              onChange={handleChange}
              onKeyDown={blockNonAlpha}
              error={touched || form.name ? fieldErrors.name : undefined}
              required
            />
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="signup-email">Email</Label>
              <Input
                id="signup-email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="name@school.edu"
                value={form.email}
                onChange={handleChange}
                error={touched || form.email ? fieldErrors.email : undefined}
                required
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="signup-phone">Phone <span className="font-normal text-muted-foreground">(optional)</span></Label>
              <Input
                id="signup-phone"
                name="phoneNo"
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                placeholder="+91 98765 43210"
                value={form.phoneNo}
                onChange={handleChange}
                onKeyDown={blockNonPhone}
                error={touched || form.phoneNo ? fieldErrors.phoneNo : undefined}
              />
            </div>
          </div>

          <div className="space-y-1.5 sm:max-w-[calc(50%-0.625rem)]">
            <Label htmlFor="signup-dob">Date of birth</Label>
            <Input
              id="signup-dob"
              name="dateOfBirth"
              type="date"
              autoComplete="bday"
              value={form.dateOfBirth}
              onChange={handleChange}
            />
          </div>
        </fieldset>

        <fieldset className="space-y-5">
          <legend className="mb-3 text-sm font-semibold text-foreground">Password</legend>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="signup-password">Password</Label>
              <div className="relative">
                <Input
                  id="signup-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  value={form.password}
                  onChange={handleChange}
                  error={touched || form.password ? fieldErrors.password : undefined}
                  className="pr-11"
                  required
                />
                {passwordToggle(showPassword, () => setShowPassword(!showPassword), "password")}
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="signup-confirm">Type it again</Label>
              <div className="relative">
                <Input
                  id="signup-confirm"
                  name="confirmPassword"
                  type={showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  value={form.confirmPassword}
                  onChange={handleChange}
                  error={touched || form.confirmPassword ? fieldErrors.confirmPassword : undefined}
                  className="pr-11"
                  required
                />
                {passwordToggle(showConfirmPassword, () => setShowConfirmPassword(!showConfirmPassword), "confirm password")}
              </div>
            </div>
          </div>
        </fieldset>

        <fieldset className="space-y-5">
          <legend className="mb-3 text-sm font-semibold text-foreground">Where you are</legend>
          <IndiaStateCitySelect
            selectedState={form.state}
            selectedCity={form.city}
            onStateChange={(state) => setForm((prev) => ({ ...prev, state }))}
            onCityChange={(city) => setForm((prev) => ({ ...prev, city }))}
            required
          />
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="signup-pincode">PIN code</Label>
              <Input
                id="signup-pincode"
                name="pincode"
                inputMode="numeric"
                autoComplete="postal-code"
                maxLength={6}
                value={form.pincode}
                onChange={handleChange}
                onKeyDown={blockNonDigits}
                error={touched || form.pincode ? fieldErrors.pincode : undefined}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="signup-country">Country</Label>
              <Input
                id="signup-country"
                name="country"
                autoComplete="country-name"
                value={form.country}
                onChange={handleChange}
              />
            </div>
          </div>
        </fieldset>

        <Button type="submit" size="lg" disabled={loading} className="w-full sm:w-auto">
          {loading ? (
            <>
              <Spinner className="h-4 w-4 border-primary-foreground/40 border-t-primary-foreground" label="Creating your account" />
              Creating your account
            </>
          ) : (
            <>
              Create account
              <ArrowRight aria-hidden="true" />
            </>
          )}
        </Button>
      </form>
    </AuthShell>
  );
};

export default SignUpPage;
