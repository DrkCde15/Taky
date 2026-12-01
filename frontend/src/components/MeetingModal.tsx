import { useEffect, useState } from "react";
import { format } from "date-fns";
import { ptBR } from "date-fns/locale";
import { Users, Clock, AlignLeft, X } from "lucide-react";
import type { Member } from "@/stores/useTaskStore";
import api from "@/utils/api";

export interface Meeting {
  id: number;
  title: string;
  starts_at: string;
  duration_minutes: number;
  description: string | null;
  creator_id: number;
  team_id: number;
  participants: { id?: number | null; name: string; email: string }[];
}

interface Props {
  date: Date;
  members: Member[];
  onClose: () => void;
  onCreate: (data: {
    title: string;
    starts_at: string;
    duration_minutes: number;
    participants: { id?: number; name: string; email: string }[];
    description: string | null;
  }) => Promise<void>;
}

export default function MeetingModal({ date, members, onClose, onCreate }: Props) {
  const [title, setTitle] = useState("Reunião");
  const [duration, setDuration] = useState(30);
  const [slots, setSlots] = useState<{ start: string; label: string }[]>([]);
  const [selectedSlot, setSelectedSlot] = useState("");
  const [loadingSlots, setLoadingSlots] = useState(true);
  const [participants, setParticipants] = useState<{ id?: number; name: string; email: string }[]>(
    [],
  );
  const [participantText, setParticipantText] = useState("");
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    let active = true;
    setLoadingSlots(true);
    setSelectedSlot("");
    api
      .get<{ start: string; label: string }[]>("/meetings/available-slots", {
        params: { day: format(date, "yyyy-MM-dd"), duration },
      })
      .then((r) => {
        if (active) setSlots(r.data);
      })
      .catch(() => {
        if (active) setSlots([]);
      })
      .finally(() => {
        if (active) setLoadingSlots(false);
      });
    return () => {
      active = false;
    };
  }, [date, duration]);

  const addParticipant = (value: string) => {
    const text = value.trim();
    if (!text) return;
    const lower = text.toLowerCase();
    const found = members.find(
      (m) =>
        m.id.toString() === text ||
        m.name.toLowerCase() === lower ||
        m.email?.toLowerCase() === lower,
    );
    const entry = found
      ? { id: found.id, name: found.name, email: found.email || "" }
      : text.includes("@")
        ? { name: text, email: text.toLowerCase() }
        : { name: text, email: "" };
    setParticipants((current) => {
      const key = (p: { id?: number; email: string; name: string }) =>
        p.id ? `id:${p.id}` : `guest:${(p.email || p.name).toLowerCase()}`;
      if (current.some((p) => key(p) === key(entry))) return current;
      return [...current, entry];
    });
    setParticipantText("");
  };

  const suggestions = participantText.trim()
    ? members
        .filter((m) => {
          const q = participantText.toLowerCase();
          return m.name.toLowerCase().includes(q) || (m.email || "").toLowerCase().includes(q);
        })
        .filter((m) => !participants.some((p) => p.id === m.id))
        .slice(0, 5)
    : [];

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onCreate({
        title: title.trim() || "Reunião",
        starts_at: selectedSlot,
        duration_minutes: duration,
        participants,
        description: description.trim() || null,
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/60 p-4 backdrop-blur-md animate-in fade-in"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="meeting-modal-title"
        onClick={(e) => e.stopPropagation()}
        className="glass-strong max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl p-6 animate-in zoom-in-95"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 id="meeting-modal-title" className="text-xl font-bold tracking-tight">
              Nova reunião
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              {format(date, "EEEE, dd 'de' MMMM 'de' yyyy", { locale: ptBR })}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar"
            className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-surface-2 hover:text-foreground"
          >
            <X size={18} />
          </button>
        </div>

        <form onSubmit={submit} className="mt-5 space-y-4">
          <div>
            <label
              htmlFor="meeting-title"
              className="text-xs font-semibold uppercase tracking-wider text-muted-foreground"
            >
              Título
            </label>
            <input
              id="meeting-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              autoFocus
              className="mt-1 w-full rounded-lg border border-border bg-surface-1 px-3 py-2 text-sm outline-none focus:border-primary"
            />
          </div>

          <div>
            <label
              htmlFor="meeting-duration"
              className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground"
            >
              <Clock size={12} /> Duração
            </label>
            <select
              id="meeting-duration"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-border bg-surface-1 px-3 py-2 text-sm outline-none focus:border-primary"
            >
              {[15, 30, 45, 60, 90, 120].map((m) => (
                <option key={m} value={m}>
                  {m} min
                </option>
              ))}
            </select>
          </div>

          <fieldset>
            <legend className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              <Clock size={12} /> Horários disponíveis
            </legend>
            {loadingSlots ? (
              <p className="mt-2 text-sm text-muted-foreground">Buscando horários...</p>
            ) : slots.length === 0 ? (
              <p className="mt-2 rounded-lg border border-border bg-surface-1 p-3 text-sm text-muted-foreground">
                Sem horários livres nesta data. Ajuste sua disponibilidade em "Meus horários".
              </p>
            ) : (
              <div className="mt-2 grid grid-cols-4 gap-2 sm:grid-cols-6">
                {slots.map((slot) => (
                  <button
                    key={slot.start}
                    type="button"
                    onClick={() => setSelectedSlot(slot.start)}
                    className={`rounded-lg border px-2 py-1.5 text-sm font-semibold transition-colors ${
                      selectedSlot === slot.start
                        ? "border-primary bg-primary/15 text-primary"
                        : "border-border bg-surface-1 text-foreground hover:border-primary/50"
                    }`}
                  >
                    {slot.label}
                  </button>
                ))}
              </div>
            )}
          </fieldset>

          <fieldset>
            <legend className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              <Users size={12} /> Participantes
            </legend>
            <p className="mt-1 text-[11px] text-muted-foreground">
              Digite um nome ou e-mail. Convidados externos também podem ser adicionados.
            </p>
            <div className="relative mt-2">
              <input
                value={participantText}
                onChange={(e) => setParticipantText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addParticipant(participantText);
                  }
                }}
                placeholder="Ex.: João ou joao@empresa.com"
                className="w-full rounded-lg border border-border bg-surface-1 px-3 py-2 text-sm outline-none focus:border-primary"
              />
              {suggestions.length > 0 && (
                <div className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-border bg-surface-2 shadow-xl">
                  {suggestions.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => addParticipant(m.name)}
                      className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm transition-colors hover:bg-primary/10"
                    >
                      <span>{m.name}</span>
                      <span className="ml-auto truncate text-xs text-muted-foreground">
                        {m.email}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
            {participantText.trim() &&
              !suggestions.some(
                (m) => m.name.toLowerCase() === participantText.trim().toLowerCase(),
              ) && (
                <button
                  type="button"
                  onClick={() => addParticipant(participantText)}
                  className="mt-1 text-xs font-semibold text-primary hover:underline"
                >
                  + Adicionar "{participantText.trim()}" como convidado
                </button>
              )}
            <div className="mt-2 flex flex-wrap gap-1.5">
              {participants.map((p) => (
                <span
                  key={p.id ? `id:${p.id}` : `guest:${(p.email || p.name).toLowerCase()}`}
                  className="inline-flex items-center gap-1 rounded-full border border-primary/30 bg-primary/10 px-2 py-1 text-xs"
                >
                  {p.name}
                  <button
                    type="button"
                    aria-label={`Remover ${p.name}`}
                    onClick={() =>
                      setParticipants((current) =>
                        current.filter(
                          (item) =>
                            (item.id
                              ? `id:${item.id}`
                              : `guest:${(item.email || item.name).toLowerCase()}`) !==
                            (p.id ? `id:${p.id}` : `guest:${(p.email || p.name).toLowerCase()}`),
                        ),
                      )
                    }
                    className="text-muted-foreground hover:text-foreground"
                  >
                    <X size={11} />
                  </button>
                </span>
              ))}
            </div>
          </fieldset>

          <div>
            <label
              htmlFor="meeting-description"
              className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground"
            >
              <AlignLeft size={12} /> Descrição
            </label>
            <textarea
              id="meeting-description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Pauta, link da chamada, observações..."
              className="mt-1 w-full resize-none rounded-lg border border-border bg-surface-1 px-3 py-2 text-sm outline-none focus:border-primary"
            />
          </div>

          <div className="flex justify-end gap-2 border-t border-border pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-border px-4 py-2 text-sm font-semibold text-muted-foreground transition-colors hover:bg-surface-2 hover:text-foreground"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || !selectedSlot}
              className="rounded-lg bg-[image:var(--gradient-primary)] px-4 py-2 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.02] disabled:opacity-50"
            >
              {saving ? "Criando..." : "Criar reunião"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
