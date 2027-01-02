import type { ReactNode } from "react";
import { SessionProvider } from "../../features/session/session";

export default function SignedInLayout({ children }: { children: ReactNode }) {
  return <SessionProvider>{children}</SessionProvider>;
}
