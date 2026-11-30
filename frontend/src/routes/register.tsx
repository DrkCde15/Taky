import { createFileRoute, Link, useNavigate, redirect } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { User, Mail, Lock, ArrowRight, Eye, EyeOff } from "lucide-react";
import { toast } from "sonner";
import { useAuthStore } from "@/stores/useAuthStore";
import { getApiErrorMessage } from "@/lib/api-errors";
import { AuthShell, Field } from "./login";
import api from "@/utils/api";

export const Route = createFileRoute("/register")({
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
  component: RegisterPage,
});

function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuthStore();
  const [data, setData] = useState({ name: "", email: "", password: "" });
  const [inviteToken, setInviteToken] = useState("");
  const [inviteStatus, setInviteStatus] = useState<"checking" | "valid" | "invalid">("checking");
  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token") ?? "";
    setInviteToken(token);
    if (!token) setInviteStatus("valid");
  }, []);

  useEffect(() => {
    if (!inviteToken) return;
    let cancelled = false;
    api
      .post("/auth/invite/validate", null, { params: { token: inviteToken } })
      .then(() => {
        if (!cancelled) setInviteStatus("valid");
      })
      .catch(() => {
        if (!cancelled) setInviteStatus("invalid");
      });
    return () => {
      cancelled = true;
    };
  }, [inviteToken]);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inviteStatus !== "valid") return;
    setLoading(true);
    try {
      await register({ ...data, ...(inviteToken ? { invite_token: inviteToken } : {}) });
      toast.success("Conta criada! Faça login para continuar.");
      navigate({ to: "/login" });
    } catch (err: unknown) {
      toast.error(getApiErrorMessage(err, "Não foi possível criar sua conta. Tente novamente."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      title="Crie sua conta"
      subtitle="Comece a organizar seu time em minutos."
      footer={
        <p>
          Já possui conta?{" "}
          <Link to="/login" className="font-semibold text-primary hover:underline">
            Entrar
          </Link>
        </p>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4">
        {inviteToken && (
          <p
            role="status"
            className={`rounded-lg px-3 py-2 text-sm ${
              inviteStatus === "invalid"
                ? "bg-destructive/10 text-destructive"
                : "bg-primary/10 text-primary"
            }`}
          >
            {inviteStatus === "checking"
              ? "Validando convite..."
              : inviteStatus === "invalid"
                ? "Este convite é inválido, expirou ou já foi utilizado."
                : "Convite válido. Crie sua conta para continuar."}
          </p>
        )}
        <Field icon={<User size={16} />} label="Nome">
          <input
            required
            value={data.name}
            onChange={(e) => setData({ ...data, name: e.target.value })}
            placeholder="Seu nome"
            className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/60"
          />
        </Field>
        <Field icon={<Mail size={16} />} label="E-mail">
          <input
            type="email"
            required
            value={data.email}
            onChange={(e) => setData({ ...data, email: e.target.value })}
            placeholder="voce@exemplo.com"
            className="w-full bg-transparent text-sm outline-none placeholder:text-muted-foreground/60"
          />
        </Field>
        <Field icon={<Lock size={16} />} label="Senha">
          <input
            type={show ? "text" : "password"}
            required
            minLength={8}
            value={data.password}
            onChange={(e) => setData({ ...data, password: e.target.value })}
            placeholder="Mínimo 8 caracteres, com maiúscula, número e símbolo"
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

        <button
          type="submit"
          disabled={loading || inviteStatus !== "valid"}
          className="group flex w-full items-center justify-center gap-2 rounded-xl bg-[image:var(--gradient-primary)] px-4 py-3 text-sm font-bold text-primary-foreground shadow-[var(--glow-primary)] transition-transform hover:scale-[1.01] active:scale-95 disabled:opacity-50"
        >
          {loading ? "Criando..." : "Criar conta"}
          <ArrowRight size={16} className="transition-transform group-hover:translate-x-0.5" />
        </button>
      </form>
    </AuthShell>
  );
}
