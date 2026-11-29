import * as React from "react";
import { cn } from "@/lib/utils";
import { controlClass } from "@/components/ui/input";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => {
  return (
    <textarea
      ref={ref}
      className={cn(controlClass, "min-h-24 py-2 leading-relaxed", className)}
      {...props}
    />
  );
});

Textarea.displayName = "Textarea";
