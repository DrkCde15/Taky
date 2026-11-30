import { createFileRoute, lazyRouteComponent, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/_app/admin")({
  beforeLoad: () => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.localStorage.getItem("auth-storage");
      const auth = raw ? JSON.parse(raw) : null;
      const user = auth?.state?.user;

      const isAdminOrOwner =
        user?.role === "admin" ||
        (user?.team_memberships?.some((m: { role?: string }) => m.role === "admin") ?? false);
      if (!isAdminOrOwner) {
        throw redirect({ to: "/tarefas" });
      }
    } catch (e) {
      if ((e as { isRedirect?: boolean })?.isRedirect) throw e;
    }
  },
  // Recharts e o analytics sao carregados apenas quando a rota e aberta.
  component: lazyRouteComponent(() => import("./-admin.lazy")),
});
