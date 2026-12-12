import type { VariantProps } from "class-variance-authority";
import { Link, type LinkProps } from "react-router-dom";
import { cn } from "@/lib/utils";
import { buttonVariants } from "./button";

/** A router link styled as a button (avoids nesting a <button> inside an <a>). */
export function ButtonLink({ className, variant, size, ...props }: LinkProps & VariantProps<typeof buttonVariants>) {
  return <Link className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
