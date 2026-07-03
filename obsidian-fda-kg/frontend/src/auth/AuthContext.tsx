import { createContext, ReactNode, useContext, useEffect, useMemo, useState } from "react";
import { api, getAccessToken, setAccessToken } from "../lib/api";
import type { AuthUser } from "../types/api";

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(getAccessToken());
  const [loading, setLoading] = useState(Boolean(getAccessToken()));

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }

    let alive = true;
    api
      .me()
      .then((currentUser) => {
        if (alive) {
          setUser(currentUser);
        }
      })
      .catch(() => {
        if (alive) {
          setAccessToken(null);
          setToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (alive) {
          setLoading(false);
        }
      });

    return () => {
      alive = false;
    };
  }, [token]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      loading,
      async login(email: string, password: string) {
        const response = await api.login(email, password);
        setAccessToken(response.access_token);
        setToken(response.access_token);
        setUser(response.user);
      },
      async register(email: string, password: string) {
        await api.register(email, password);
        const response = await api.login(email, password);
        setAccessToken(response.access_token);
        setToken(response.access_token);
        setUser(response.user);
      },
      logout() {
        setAccessToken(null);
        setToken(null);
        setUser(null);
      },
    }),
    [loading, token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
