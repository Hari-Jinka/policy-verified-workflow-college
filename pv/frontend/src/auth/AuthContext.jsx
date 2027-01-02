import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api, { setUnauthorizedHandler, tokenStore } from "../api/client.js";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!tokenStore.get()); // checking a saved session

  const clear = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  useEffect(() => { setUnauthorizedHandler(clear); }, [clear]); // braces matter: a returned function would run as a cleanup

  useEffect(() => {
    if (!tokenStore.get()) return;
    api.get("/auth/me").then((r) => setUser(r.data)).catch(clear).finally(() => setLoading(false));
  }, [clear]);

  const login = useCallback(async (username, password) => {
    const { data } = await api.post("/auth/login", { username, password });
    tokenStore.set(data.token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try { await api.post("/auth/logout"); } catch { /* the session may already be gone */ }
    clear();
  }, [clear]);

  const value = useMemo(() => ({ user, loading, login, logout }), [user, loading, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
