import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { useState } from "react";
import { Mail, ArrowLeft, Send } from "lucide-react";
import { toast } from "sonner";
import api from "@/utils/api";
import { getApiErrorMessage } from "@/lib/api-errors";
import { AuthShell, Field } from "./login";

export const Route = createFileRoute("/forgot-password")({
  beforeLoad: () => {
    if (typeof window === "undefined") return;
    try {
      const raw = window.localStorage.getItem("auth-storage");
      const auth = raw ? JSON.parse(raw) : null;
      if (auth?.state?.user) throw redirect({ to: "/tarefas" });
    } catch (e) {
      if ((e as any)?.isRedirect) throw e;
    }
  },
  component: ForgotPasswordPage,
});

function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.post("/auth/forgot-password", { email });
      setSent(true);
      toast.success("E-mail de redefinição enviado!");
    } catch (err: unknown) {
      toast.error(getApiErrorMessage(err, "Não foi possível enviar o e-mail. Tente novamente."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Esqueceu a senha?"
      subtitle="Digite seu e-mail para receber um link de redefinição."
      footer={
        <p>
          <Link
            to="/login"
            className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
          >
            <ArrowLeft size={14} /> Voltar ao login
          </Link>
        </p>
      }
    >
      {sent ? (
        <div className="space-y-4 text-center">
          <div className="rounded-xl bg-primary/10 p-4 text-sm text-foreground">
            Se o e-mail estiver cadastrado, você receberá um link de redefinição em
            breve.
          </div>
          <Link
            to="/login"
            className="inline-flex items-center gap-2 rounded-xl bg-[image:var(--gradient-primary)] px-4 py-3 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.01] active:scale-95"
          >
            <ArrowLeft size={16} /> Voltar ao login
          </Link>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          <Field icon={<Mail size={16} />} label="E-mail">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="voce@exemplo.com"
              className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/60"
            />
          </Field>
          <button
            type="submit"
            disabled={loading}
            className="group flex w-full items-center justify-center gap-2 rounded-xl bg-[image:var(--gradient-primary)] px-4 py-3 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.01] active:scale-95 disabled:opacity-50"
          >
            {loading ? "Enviando..." : "Enviar link de redefinição"}
            <Send size={16} className="transition-transform group-hover:translate-x-0.5" />
          </button>
        </form>
      )}
    </AuthShell>
  );
}
