"use client";

import { forwardRef, type ReactNode } from "react";
import NextLink from "next/link";
import { LinkProvider, TooltipProvider, type LinkComponentProps } from "@cloudflare/kumo";

const AppLink = forwardRef<HTMLAnchorElement, LinkComponentProps>(function AppLink(
  { href, to, target, ...props },
  ref,
) {
  const dest = href ?? to ?? "";
  if (
    !dest ||
    dest.startsWith("#") ||
    dest.startsWith("http://") ||
    dest.startsWith("https://") ||
    target === "_blank"
  ) {
    return <a ref={ref} href={dest || undefined} target={target} {...props} />;
  }
  return <NextLink ref={ref} href={dest} {...props} />;
});

export function KumoProviders({ children }: { children: ReactNode }) {
  return (
    <LinkProvider component={AppLink}>
      <TooltipProvider delay={350}>{children}</TooltipProvider>
    </LinkProvider>
  );
}
