import { create } from "zustand";
import { persist } from "zustand/middleware";
import api, { onAuthTokenChange, setAuthToken } from "../utils/api";
import { getApiErrorMessage } from "@/lib/api-errors";

export interface AuthUser {
  id: number;
  name: string;
  email: string;
  role?: string;
  avatar?: string;
  team_id?: number | null;
  team_memberships?: {
    id: number;
    team_id: number;
    role: string;
    created_at: string;
  }[];
}

interface AuthState {
  user: AuthUser | null;
  token: string | null;
  setUser: (user: AuthUser | null) => void;
  setToken: (token: string | null) => void;
  login: (email: string, password: string) => Promise<unknown>;
  register: (data: {
    name: string;
    email: string;
    password: string;
    invite_token?: string;
  }) => Promise<unknown>;
  updateProfile: (data: { name?: string; email?: string; avatar?: string }) => Promise<unknown>;
  /** Renova o access token usando o cookie HttpOnly (ex.: apos recarregar a pagina). */
  bootstrap: () => Promise<boolean>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      token: null,

      setUser: (user) => set({ user }),
      setToken: (token) => setAuthToken(token),

      login: async (email, password) => {
        const formData = new FormData();
        formData.append("username", email);
        formData.append("password", password);
        try {
          const response = await api.post("/auth/token", formData);
          setAuthToken(response.data.access_token);
          set({ user: response.data.user });
          return response.data;
        } catch (error: unknown) {
          throw getApiErrorMessage(error, "Não foi possível entrar. Tente novamente.", "login");
        }
      },

      register: async (userData) => {
        try {
          const response = await api.post("/auth/register", userData);
          return response.data;
        } catch (error: unknown) {
          throw getApiErrorMessage(error, "Não foi possível criar sua conta. Tente novamente.");
        }
      },

      updateProfile: async (data) => {
        try {
          const response = await api.put("/auth/me", data);
          set({ user: response.data });
          return response.data;
        } catch (error: unknown) {
          throw getApiErrorMessage(error, "Não foi possível atualizar seu perfil.");
        }
      },

      bootstrap: async () => {
        try {
          const resp = await api.post("/auth/refresh");
          setAuthToken(resp.data.access_token);
          set({ user: resp.data.user });
          return true;
        } catch {
          setAuthToken(null);
          set({ user: null });
          return false;
        }
      },

      logout: async () => {
        try {
          await api.post("/auth/logout");
        } catch {
          // Mesmo sem conexao, a sessao local e encerrada.
        }
        setAuthToken(null);
        set({ user: null });
      },
    }),
    {
      name: "auth-storage",
      // Nada de token (nem refresh) em localStorage.
      partialize: (state) => ({ user: state.user }) as AuthState,
    },
  ),
);

onAuthTokenChange((token) => useAuthStore.setState({ token }));
