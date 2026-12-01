import { useEffect, useState } from "react";
import { Clock, X } from "lucide-react";
import { toast } from "sonner";
import api from "@/utils/api";
import { getApiErrorMessage } from "@/lib/api-errors";

const DAYS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
const DEFAULTS = DAYS.map((_, weekday) => ({
  weekday,
  enabled: weekday < 5,
  start_time: "09:00",
  end_time: "18:00",
  slot_minutes: 30,
}));

type Rule = (typeof DEFAULTS)[number];

interface Props {
  onClose: () => void;
}

export default function AvailabilityModal({ onClose }: Props) {
  const [rules, setRules] = useState<Rule[]>(DEFAULTS);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get<Omit<Rule, "enabled">[]>("/availability")
      .then((resp) => {
        if (resp.data.length === 0) return;
        setRules(
          DEFAULTS.map((d) => {
            const saved = resp.data.find((r) => r.weekday === d.weekday);
            return saved ? { ...d, ...saved, enabled: true } : { ...d, enabled: false };
          }),
        );
      })
      .catch(() => {});
  }, []);

  const update = (weekday: number, patch: Partial<Rule>) => {
    setRules((current) => current.map((r) => (r.weekday === weekday ? { ...r, ...patch } : r)));
  };

  const save = async () => {
    setSaving(true);
    try {
      await api.put(
        "/availability",
        rules
          .filter((r) => r.enabled)
          .map((r) => ({
            weekday: r.weekday,
            start_time: r.start_time,
            end_time: r.end_time,
            slot_minutes: r.slot_minutes,
          })),
      );
      toast.success("Horários salvos!");
      onClose();
    } catch (err: unknown) {
      toast.error(getApiErrorMessage(err, "Não foi possível salvar os horários."));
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
        aria-labelledby="availability-title"
        onClick={(e) => e.stopPropagation()}
        className="glass-strong max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl p-6 animate-in zoom-in-95"
      >
        <div className="flex items-start justify-between">
          <div>
            <h3 id="availability-title" className="text-xl font-bold tracking-tight">
              Meus horários
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Defina quando você aceita reuniões e o intervalo entre os horários.
            </p>
          </div>
          <button
            onClick={onClose}
            aria-label="Fechar"
            className="rounded-lg p-1.5 text-muted-foreground hover:bg-surface-2 hover:text-foreground"
          >
            <X size={18} />
          </button>
        </div>

        <div className="mt-5 space-y-2">
          {rules.map((r) => (
            <div
              key={r.weekday}
              className="grid grid-cols-[auto_1fr_auto_auto_auto] items-center gap-2 rounded-lg border border-border bg-surface-1 p-2"
            >
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={r.enabled}
                  onChange={(e) => update(r.weekday, { enabled: e.target.checked })}
                  className="h-4 w-4 accent-[var(--color-primary)]"
                />
                <span className="w-16">{DAYS[r.weekday]}</span>
              </label>
              <input
                type="time"
                aria-label={`Início de ${DAYS[r.weekday]}`}
                disabled={!r.enabled}
                value={r.start_time}
                onChange={(e) => update(r.weekday, { start_time: e.target.value })}
                className="w-full rounded-md border border-border bg-surface-2 px-2 py-1 text-sm outline-none focus:border-primary disabled:opacity-40"
              />
              <input
                type="time"
                aria-label={`Fim de ${DAYS[r.weekday]}`}
                disabled={!r.enabled}
                value={r.end_time}
                onChange={(e) => update(r.weekday, { end_time: e.target.value })}
                className="w-full rounded-md border border-border bg-surface-2 px-2 py-1 text-sm outline-none focus:border-primary disabled:opacity-40"
              />
              <select
                aria-label={`Intervalo de ${DAYS[r.weekday]}`}
                disabled={!r.enabled}
                value={r.slot_minutes}
                onChange={(e) => update(r.weekday, { slot_minutes: Number(e.target.value) })}
                className="rounded-md border border-border bg-surface-2 px-2 py-1 text-sm outline-none focus:border-primary disabled:opacity-40"
              >
                {[15, 30, 45, 60].map((m) => (
                  <option key={m} value={m}>
                    {m} min
                  </option>
                ))}
              </select>
              <Clock size={14} className="text-muted-foreground" />
            </div>
          ))}
        </div>

        <div className="mt-6 flex justify-end gap-2 border-t border-border pt-4">
          <button
            onClick={onClose}
            className="rounded-lg border border-border px-4 py-2 text-sm font-semibold text-muted-foreground hover:bg-surface-2 hover:text-foreground"
          >
            Cancelar
          </button>
          <button
            onClick={save}
            disabled={saving}
            className="rounded-lg bg-[image:var(--gradient-primary)] px-4 py-2 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] disabled:opacity-50"
          >
            {saving ? "Salvando..." : "Salvar horários"}
          </button>
        </div>
      </div>
    </div>
  );
}
