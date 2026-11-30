import type { AxiosError } from "axios";

const NETWORK_MESSAGE =
  "Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.";
const SERVER_MESSAGE = "O servidor está indisponível no momento. Tente novamente em instantes.";

function detailToString(detail: unknown): string | null {
  if (typeof detail === "string" && detail.trim()) return detail.trim();
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item: { msg?: string }) => (typeof item?.msg === "string" ? item.msg : ""))
      .filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  return null;
}

/**
 * Traduz falhas de API em mensagens úteis para o usuario.
 * Erros de rede (servidor fora, CORS, DNS) nao tem response e recebem uma
 * mensagem especifica, diferente de credenciais invalidas.
 */
export function getApiErrorMessage(error: unknown, fallback: string, context?: "login"): string {
  if (typeof error === "string" && error.trim()) {
    // Fallbacks antigos em ingles nao devem aparecer na interface.
    if (/^(login failed|registration failed|update failed)$/i.test(error.trim())) {
      return fallback;
    }
    return error.trim();
  }

  const err = error as AxiosError<{ detail?: unknown }> | undefined;
  if (!err?.response) return NETWORK_MESSAGE;

  const detail = detailToString(err.response.data?.detail);
  if (detail) {
    if (/^(login failed|registration failed|update failed)$/i.test(detail)) return fallback;
    return detail;
  }

  const status = err.response.status;
  if (status === 401 && context === "login") return "E-mail ou senha incorretos.";
  if (status === 422) return "Confira os dados informados e tente novamente.";
  if (status >= 500) return SERVER_MESSAGE;
  return fallback;
}
