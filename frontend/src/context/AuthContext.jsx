import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem("creditiq_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  const persistSession = useCallback((tokenData) => {
    localStorage.setItem("creditiq_access_token", tokenData.access_token);
    localStorage.setItem("creditiq_refresh_token", tokenData.refresh_token);
    localStorage.setItem("creditiq_user", JSON.stringify(tokenData.user));
    setUser(tokenData.user);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("creditiq_access_token");
    localStorage.removeItem("creditiq_refresh_token");
    localStorage.removeItem("creditiq_user");
    setUser(null);
  }, []);

  useEffect(() => {
    const handleExpired = () => logout();
    window.addEventListener("creditiq:auth-expired", handleExpired);
    return () => window.removeEventListener("creditiq:auth-expired", handleExpired);
  }, [logout]);

  useEffect(() => {
    const token = localStorage.getItem("creditiq_access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then((res) => {
        setUser(res.data);
        localStorage.setItem("creditiq_user", JSON.stringify(res.data));
      })
      .catch(() => {
        logout();
      })
      .finally(() => setLoading(false));
  }, [logout]);

  const login = async (email, password) => {
    const res = await api.post("/auth/login", { email, password });
    persistSession(res.data);
    return res.data.user;
  };

  const register = async (fullName, email, password) => {
    const res = await api.post("/auth/register", {
      full_name: fullName,
      email,
      password,
    });
    persistSession(res.data);
    return res.data.user;
  };

  const refreshProfile = async () => {
    const res = await api.get("/auth/me");
    setUser(res.data);
    localStorage.setItem("creditiq_user", JSON.stringify(res.data));
    return res.data;
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
