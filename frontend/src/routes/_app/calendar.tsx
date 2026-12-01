import { createFileRoute } from "@tanstack/react-router";
import { useCallback, useEffect, useMemo, useState } from "react";
import Calendar from "react-calendar";
import "react-calendar/dist/Calendar.css";
import { endOfMonth, format, isSameDay, startOfMonth } from "date-fns";
import { ptBR } from "date-fns/locale";
import { Calendar as CalIcon, Clock, AlertCircle, Users, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import Navbar from "@/components/Navbar";
import MeetingModal, { type Meeting } from "@/components/MeetingModal";
import { useTaskStore, type Task } from "@/stores/useTaskStore";
import { useAuthStore } from "@/stores/useAuthStore";
import ConfirmModal from "@/components/ConfirmModal";
import AvailabilityModal from "@/components/AvailabilityModal";
import api from "@/utils/api";
import { getApiErrorMessage } from "@/lib/api-errors";

export const Route = createFileRoute("/_app/calendar")({
  component: CalendarPage,
});

const PRIO_DOT: Record<string, string> = {
  high: "bg-destructive",
  medium: "bg-warning",
  low: "bg-success",
};

function CalendarPage() {
  const { tasks, fetchTasks, members, fetchMembers } = useTaskStore();
  const [selected, setSelected] = useState<Date>(new Date());
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [modalDate, setModalDate] = useState<Date | null>(null);
  const [meetingToDelete, setMeetingToDelete] = useState<Meeting | null>(null);
  const [showAvailability, setShowAvailability] = useState(false);
  const currentUser = useAuthStore((s) => s.user);

  const loadMeetings = useCallback(async (day: Date) => {
    const resp = await api.get<Meeting[]>("/meetings", {
      params: {
        from: format(startOfMonth(day), "yyyy-MM-dd"),
        to: format(endOfMonth(day), "yyyy-MM-dd"),
      },
    });
    setMeetings(resp.data);
  }, []);

  useEffect(() => {
    const c = new AbortController();
    fetchTasks(undefined, c.signal);
    fetchMembers(c.signal);
    return () => c.abort();
  }, [fetchTasks, fetchMembers]);

  const tasksByDay = useMemo(() => {
    const map = new Map<string, Task[]>();
    tasks.forEach((t) => {
      if (!t.dueDate) return;
      const key = format(new Date(t.dueDate), "yyyy-MM-dd");
      const arr = map.get(key) ?? [];
      arr.push(t);
      map.set(key, arr);
    });
    return map;
  }, [tasks]);

  useEffect(() => {
    loadMeetings(selected).catch(() => {});
  }, [selected, loadMeetings]);

  const dayTasks = useMemo(
    () => tasks.filter((t) => t.dueDate && isSameDay(new Date(t.dueDate), selected)),
    [tasks, selected],
  );

  const dayMeetings = useMemo(
    () => meetings.filter((m) => isSameDay(new Date(m.starts_at), selected)),
    [meetings, selected],
  );

  const meetingsByDay = useMemo(() => {
    const map = new Map<string, number>();
    meetings.forEach((m) => {
      const key = format(new Date(m.starts_at), "yyyy-MM-dd");
      map.set(key, (map.get(key) ?? 0) + 1);
    });
    return map;
  }, [meetings]);

  const memberName = (id: string) => members.find((m) => String(m.id) === id)?.name ?? "—";

  return (
    <>
      <Navbar />
      <main id="main-content" className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8">
        <div className="mb-6">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Cronograma
          </p>
          <div className="flex flex-wrap items-center gap-4">
            <h1 className="text-gradient mt-1 text-3xl font-black tracking-tight sm:text-4xl">
              Calendário
            </h1>
            <button
              onClick={() => setShowAvailability(true)}
              className="mt-2 rounded-lg border border-border bg-surface-1 px-3 py-1.5 text-xs font-semibold text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground"
            >
              Meus horários
            </button>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <div className="glass rounded-2xl p-4 sm:p-6">
            <div className="rc-Taky">
              <Calendar
                value={selected}
                onChange={(v) => {
                  const day = v as Date;
                  setSelected(day);
                  setModalDate(day);
                }}
                tileContent={({ date }) => {
                  const key = format(date, "yyyy-MM-dd");
                  const t = tasksByDay.get(key);
                  const meetingCount = meetingsByDay.get(key) ?? 0;
                  if ((!t || t.length === 0) && meetingCount === 0) return null;
                  return (
                    <div className="mt-1 flex justify-center gap-0.5">
                      {t?.slice(0, 3).map((task) => (
                        <span
                          key={task.id}
                          className={`h-1.5 w-1.5 rounded-full ${
                            PRIO_DOT[task.priority] ?? "bg-primary"
                          }`}
                        />
                      ))}
                      {meetingCount > 0 && (
                        <span
                          title={`${meetingCount} reunião(ões)`}
                          aria-label={`${meetingCount} reunião(ões)`}
                          className="flex h-4 min-w-4 items-center justify-center rounded-full bg-purple-400 px-1 text-[9px] font-bold leading-none text-background"
                        >
                          {meetingCount}
                        </span>
                      )}
                    </div>
                  );
                }}
              />
            </div>
          </div>

          <aside className="glass flex flex-col rounded-2xl p-5">
            <div className="flex items-center gap-2 border-b border-border pb-3">
              <CalIcon size={16} className="text-primary" />
              <h3 className="text-sm font-bold">
                {format(selected, "dd 'de' MMMM, yyyy", { locale: ptBR })}
              </h3>
              <span className="ml-auto rounded-full bg-surface-3 px-2 py-0.5 text-[10px] font-bold">
                {dayMeetings.length + dayTasks.length}
              </span>
              <button
                onClick={() => setModalDate(selected)}
                title="Nova reunião"
                className="rounded-lg bg-[image:var(--gradient-primary)] p-1.5 text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-105"
              >
                <Plus size={14} strokeWidth={2.5} />
              </button>
            </div>

            <div className="mt-3 flex-1 space-y-2 overflow-y-auto">
              {dayMeetings.map((m) => (
                <div
                  key={`meeting-${m.id}`}
                  className="rounded-xl border border-purple-400/30 bg-purple-400/5 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-purple-400/15 px-1.5 py-0.5 text-[10px] font-bold uppercase text-purple-300">
                      Reunião
                    </span>
                    <span className="font-mono text-[10px] text-muted-foreground">
                      {format(new Date(m.starts_at), "HH:mm")} · {m.duration_minutes} min
                    </span>
                    {(currentUser?.id === m.creator_id || currentUser?.role === "admin") && (
                      <button
                        onClick={() => setMeetingToDelete(m)}
                        aria-label={`Excluir reunião ${m.title}`}
                        title="Excluir reunião"
                        className="rounded-md p-1 text-muted-foreground transition-colors hover:bg-destructive/15 hover:text-destructive"
                      >
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                  <h4 className="mt-1.5 text-sm font-semibold">{m.title}</h4>
                  {m.description && (
                    <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">
                      {m.description}
                    </p>
                  )}
                  {m.participants.length > 0 && (
                    <p className="mt-2 flex items-center gap-1 text-xs text-muted-foreground">
                      <Users size={11} />
                      <span className="truncate">
                        {m.participants.map((p) => p.name).join(", ")}
                      </span>
                    </p>
                  )}
                </div>
              ))}

              {dayMeetings.length === 0 && dayTasks.length === 0 ? (
                <div className="grid place-items-center py-10 text-center text-sm text-muted-foreground">
                  <AlertCircle size={32} className="mb-2 opacity-30" />
                  Nada para esta data. Clique no dia para criar uma reunião.
                </div>
              ) : (
                dayTasks.map((t) => (
                  <div
                    key={t.id}
                    className="rounded-xl border border-border bg-surface-1 p-3 transition-colors hover:border-primary/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                          t.priority === "high"
                            ? "bg-destructive/15 text-destructive"
                            : t.priority === "medium"
                              ? "bg-warning/15 text-warning"
                              : "bg-success/15 text-success"
                        }`}
                      >
                        {t.priority}
                      </span>
                      <span className="font-mono text-[10px] text-muted-foreground">#{t.id}</span>
                    </div>
                    <h4 className="mt-1.5 text-sm font-semibold">{t.title}</h4>
                    <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
                      <span>{memberName(t.memberId)}</span>
                      <span className="inline-flex items-center gap-1">
                        <Clock size={11} />
                        {t.timeSpent}h
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </aside>
        </div>
      </main>

      {modalDate && (
        <MeetingModal
          date={modalDate}
          members={members}
          onClose={() => setModalDate(null)}
          onCreate={async (data) => {
            try {
              await api.post("/meetings", data);
              await loadMeetings(modalDate);
              setSelected(modalDate);
              setModalDate(null);
              toast.success("Reunião criada!");
            } catch (err: unknown) {
              toast.error(getApiErrorMessage(err, "Não foi possível criar a reunião."));
            }
          }}
        />
      )}

      {showAvailability && <AvailabilityModal onClose={() => setShowAvailability(false)} />}

      {meetingToDelete && (
        <ConfirmModal
          title="Excluir reunião?"
          message={`A reunião "${meetingToDelete.title}" será removida do calendário.`}
          onCancel={() => setMeetingToDelete(null)}
          onConfirm={async () => {
            try {
              await api.delete(`/meetings/${meetingToDelete.id}`);
              await loadMeetings(selected);
              toast.success("Reunião excluída!");
            } catch (err: unknown) {
              toast.error(getApiErrorMessage(err, "Não foi possível excluir a reunião."));
            } finally {
              setMeetingToDelete(null);
            }
          }}
        />
      )}
    </>
  );
}
