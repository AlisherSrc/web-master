import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  authApi,
  clearTokens,
  getStoredTokens,
  registerAuthCallbacks,
  saveTokens,
} from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [tokens, setTokens] = useState(() => getStoredTokens());
  const [loading, setLoading] = useState(true);

  const logout = useCallback(() => {
    clearTokens();
    setTokens({ accessToken: null, refreshToken: null });
    setUser(null);
  }, []);

  useEffect(() => {
    registerAuthCallbacks({
      onUpdate: (nextTokens) => setTokens(nextTokens),
      onLogout: () => {
        setTokens({ accessToken: null, refreshToken: null });
        setUser(null);
      },
    });
  }, []);

  const hydrateUser = useCallback(async () => {
    const stored = getStoredTokens();
    if (!stored.accessToken && !stored.refreshToken) {
      setLoading(false);
      return;
    }
    try {
      const me = await authApi.getMe();
      setUser(me);
      setTokens(getStoredTokens());
    } catch {
      clearTokens();
      setTokens({ accessToken: null, refreshToken: null });
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    hydrateUser();
  }, [hydrateUser]);

  const applyAuthResponse = useCallback((data) => {
    saveTokens(data.access_token, data.refresh_token);
    setTokens({ accessToken: data.access_token, refreshToken: data.refresh_token });
    setUser(data.user);
    return data.user;
  }, []);

  const login = useCallback(
    async (credentials) => {
      const data = await authApi.login(credentials);
      return applyAuthResponse(data);
    },
    [applyAuthResponse]
  );

  const signup = useCallback(
    async (payload) => {
      const data = await authApi.signup(payload);
      return applyAuthResponse(data);
    },
    [applyAuthResponse]
  );

  const updateProfile = useCallback(
    async (payload) => {
      const data = await authApi.updateMe(payload);
      return applyAuthResponse(data);
    },
    [applyAuthResponse]
  );

  const updateUsername = useCallback(
    async (username) => {
      const data = await authApi.updateUsername(username);
      return applyAuthResponse(data);
    },
    [applyAuthResponse]
  );

  const changePassword = useCallback(async (payload) => {
    return authApi.changePassword(payload);
  }, []);

  const refreshSession = useCallback(async () => {
    const { refreshToken } = getStoredTokens();
    if (!refreshToken) throw new Error("No refresh token available.");
    const data = await authApi.refresh(refreshToken);
    saveTokens(data.access_token, data.refresh_token);
    setTokens({ accessToken: data.access_token, refreshToken: data.refresh_token });
    const me = await authApi.getMe();
    setUser(me);
    return data;
  }, []);

  const reloadMe = useCallback(async () => {
    const me = await authApi.getMe();
    setUser(me);
    return me;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        tokens,
        loading,
        isAuthenticated: Boolean(user && tokens.accessToken),
        login,
        signup,
        logout,
        updateProfile,
        updateUsername,
        changePassword,
        refreshSession,
        reloadMe,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
