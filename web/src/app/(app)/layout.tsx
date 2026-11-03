import { AppShell } from "@/components/app-shell";
import { AuthProvider } from "@/lib/auth";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <AuthProvider>
      <AppShell>{children}</AppShell>
    </AuthProvider>
  );
}
