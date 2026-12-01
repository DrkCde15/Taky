import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { Lock, Eye, EyeOff, CheckCircle, ArrowLeft, AlertCircle } from "lucide-react";
import { toast } from "sonner";
import api from "@/utils/api";
import { getApiErrorMessage } from "@/lib/api-errors";
import { AuthShell, Field } from "./login";

export const Route = createFileRoute("/reset-password")({
  validateSearch: (search: Record<string, unknown>) => ({
    token: (search.token as string) || "",
  }),
  component: ResetPasswordPage,
});

function ResetPasswordPage() {
  const { token } = Route.useSearch();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== confirm) {
      toast.error("As senhas não conferem");
      return;
    }
    setLoading(true);
    try {
      await api.post("/auth/reset-password", { token, password });
      setDone(true);
      toast.success("Senha redefinida com sucesso!");
    } catch (err: unknown) {
      toast.error(
        getApiErrorMessage(err, "Não foi possível redefinir sua senha. Tente novamente."),
      );
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <AuthShell
        title="Link inválido"
        subtitle="O link de redefinição de senha é inválido ou expirou."
        footer={
          <Link to="/forgot-password" className="font-semibold text-primary hover:underline">
            Solicitar novo link
          </Link>
        }
      >
        <div className="flex items-center gap-2 rounded-xl bg-destructive/10 p-4 text-sm text-destructive">
          <AlertCircle size={16} />
          Token de redefinição não encontrado na URL.
        </div>
      </AuthShell>
    );
  }

  if (done) {
    return (
      <AuthShell
        title="Senha redefinida!"
        subtitle="Sua senha foi alterada com sucesso."
        footer={null}
      >
        <div className="space-y-4 text-center">
          <CheckCircle size={48} className="mx-auto text-green-500" />
          <p className="text-sm text-muted-foreground">Você já pode entrar com sua nova senha.</p>
          <Link
            to="/login"
            className="inline-flex items-center gap-2 rounded-xl bg-[image:var(--gradient-primary)] px-4 py-3 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.01] active:scale-95"
          >
            <ArrowLeft size={16} /> Ir para o login
          </Link>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Redefinir senha"
      subtitle="Digite sua nova senha."
      footer={
        <Link
          to="/login"
          className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
        >
          <ArrowLeft size={14} /> Voltar ao login
        </Link>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4">
        <Field icon={<Lock size={16} />} label="Nova senha">
          <input
            type={show ? "text" : "password"}
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/60"
          />
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            className="text-muted-foreground hover:text-foreground"
          >
            {show ? <EyeOff size={16} /> : <Eye size={16} />}
          </button>
        </Field>

        <Field icon={<Lock size={16} />} label="Confirmar senha">
          <input
            type={show ? "text" : "password"}
            required
            minLength={8}
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            placeholder="••••••••"
            className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/60"
          />
        </Field>

        <button
          type="submit"
          disabled={loading}
          className="group flex w-full items-center justify-center gap-2 rounded-xl bg-[image:var(--gradient-primary)] px-4 py-3 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.01] active:scale-95 disabled:opacity-50"
        >
          {loading ? "Redefinindo..." : "Redefinir senha"}
          <CheckCircle size={16} />
        </button>
      </form>
    </AuthShell>
  );
}
