import { Outlet, createFileRoute, redirect, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";

import { useAuthStore } from "@/stores/useAuthStore";
import { useNotificationStore } from "@/stores/useNotificationStore";
import TeamSelectionModal from "@/components/TeamSelectionModal";
import { wsClient } from "@/lib/websocket";

export const Route = createFileRoute("/_app")({
  beforeLoad: () => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.localStorage.getItem("auth-storage");
      const auth = raw ? JSON.parse(raw) : null;
      // O access token so e restaurado via cookie HttpOnly no bootstrap.
      if (!auth?.state?.user) {
        throw redirect({ to: "/login" });
      }
    } catch (e) {
      if ((e as { isRedirect?: boolean })?.isRedirect) throw e;
      throw redirect({ to: "/login" });
    }
  },
  component: AppLayout,
});

function AppLayout() {
  const { token, bootstrap } = useAuthStore();
  const { fetchNotifications, fetchUnreadCount } = useNotificationStore();
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!useAuthStore.getState().token) {
        await bootstrap();
      }
      if (!cancelled) setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [bootstrap]);

  useEffect(() => {
    if (ready && !useAuthStore.getState().token) {
      navigate({ to: "/login", replace: true });
    }
  }, [ready, navigate, token]);

  useEffect(() => {
    if (!token) return;
    fetchNotifications();
    fetchUnreadCount();
    wsClient.connectNotifications();
    const refresh = () => {
      fetchNotifications();
      fetchUnreadCount();
    };
    wsClient.on("NOTIFICATION_CREATED", refresh);
    // Fallback raro: reconexao perdida. O normal e o evento do WebSocket.
    const id = window.setInterval(() => fetchUnreadCount(), 5 * 60_000);
    return () => {
      wsClient.off("NOTIFICATION_CREATED", refresh);
      wsClient.disconnectNotifications();
      window.clearInterval(id);
    };
  }, [token, fetchNotifications, fetchUnreadCount]);

  if (!ready) return null;

  return (
    <div className="min-h-screen">
      <TeamSelectionModal />
      <Outlet />
    </div>
  );
}
