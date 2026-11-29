import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import { cn } from "@/lib/utils";

type FormMessageProps = {
  message?: string;
  type?: "success" | "error" | "info";
  className?: string;
};

const tone = {
  success: { cls: "bg-success-soft text-success", Icon: CheckCircle2 },
  error: { cls: "bg-danger-soft text-destructive", Icon: AlertCircle },
  info: { cls: "bg-info-soft text-accent-foreground", Icon: Info },
} as const;

export function FormMessage({ message, type = "info", className }: FormMessageProps) {
  if (!message) {
    return null;
  }
  const { cls, Icon } = tone[type];

  return (
    <div
      role={type === "error" ? "alert" : "status"}
      className={cn("flex items-start gap-2 rounded-md px-3 py-2.5 text-sm", cls, className)}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}
