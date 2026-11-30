import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";

// Produto interno: nao ha landing publica. A decisao e feita no cliente porque
// o SSR nao tem acesso ao localStorage (onde fica o usuario persistido).
export const Route = createFileRoute("/")({
  component: RootRedirect,
});

function RootRedirect() {
  const navigate = useNavigate();

  useEffect(() => {
    let authenticated = false;
    try {
      const raw = window.localStorage.getItem("auth-storage");
      const auth = raw ? JSON.parse(raw) : null;
      authenticated = Boolean(auth?.state?.user);
    } catch {
      // Sem sessao valida: vai para o login.
    }
    navigate({ to: authenticated ? "/tarefas" : "/login", replace: true });
  }, [navigate]);

  return null;
}
