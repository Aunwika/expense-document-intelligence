import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { api, getToken, setToken, User } from "./api";

interface SystemInfo { extractor: string; is_mock: boolean; model: string | null; max_upload_mb: number }
interface AuthState { user: User | null; info: SystemInfo | null; ready: boolean; setUser: (u: User | null) => void; logout: () => void }
const Ctx = createContext<AuthState>(null as unknown as AuthState);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [ready, setReady] = useState(false);
  const logout = () => { setToken(null); setUser(null); };

  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener("edi-logout", onLogout);
    if (getToken()) api<User>("/api/auth/me").then(setUser).catch(() => setUser(null)).finally(() => setReady(true));
    else setReady(true);
    return () => window.removeEventListener("edi-logout", onLogout);
  }, []);
  useEffect(() => { if (user) api<SystemInfo>("/api/system/info").then(setInfo).catch(() => {}); }, [user]);

  return <Ctx.Provider value={{ user, info, ready, setUser, logout }}>{children}</Ctx.Provider>;
}
