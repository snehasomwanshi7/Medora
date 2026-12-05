import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import { loginUser as apiLogin, registerUser as apiRegister, getMe } from '../api/doctorApi';

const AuthContext = createContext(null);

/**
 * Decode a JWT token payload (base64url decode).
 */
function decodeToken(token) {
  try {
    const base64Url = token.split('.')[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    return JSON.parse(jsonPayload);
  } catch {
    return null;
  }
}

/**
 * Check if a JWT token is expired.
 */
function isTokenExpired(token) {
  const payload = decodeToken(token);
  if (!payload || !payload.exp) return true;
  return Date.now() >= payload.exp * 1000;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('df_token'));
  const [loading, setLoading] = useState(true);

  // Restore user from stored token on mount
  useEffect(() => {
    const storedToken = localStorage.getItem('df_token');
    const storedUser = localStorage.getItem('df_user');

    if (storedToken && !isTokenExpired(storedToken)) {
      setToken(storedToken);
      if (storedUser) {
        try {
          const parsed = JSON.parse(storedUser);
          setUser(parsed);
          if (!parsed?.phone && !parsed?.phone_no) {
            getMe()
              .then((me) => {
                if (!me) return;
                const hydrated = {
                  ...parsed,
                  phone: me.phone || me.phone_no || '',
                  phone_no: me.phone_no || me.phone || '',
                  mobile_number: me.mobile_number || me.phone || '',
                  dob: me.dob || parsed.dob || null,
                  gender: me.gender || parsed.gender || null,
                };
                setUser(hydrated);
                localStorage.setItem('df_user', JSON.stringify(hydrated));
              })
              .catch(() => {});
          }
        } catch {
          setUser(null);
        }
      }
    } else {
      // Clear expired
      localStorage.removeItem('df_token');
      localStorage.removeItem('df_user');
      setToken(null);
      setUser(null);
    }
    setLoading(false);
  }, []);

  const setSession = useCallback((tokenStr, userData) => {
    setToken(tokenStr);
    setUser(userData);
    localStorage.setItem('df_token', tokenStr);
    localStorage.setItem('df_user', JSON.stringify(userData));
  }, []);

  const login = useCallback(async (email, password) => {
    const data = await apiLogin({ email, password });
    setToken(data.token);
    const userData = {
      user_id: data.user_id,
      email: data.email,
      role: data.role,
      is_active: data.is_active,
      profile_id: data.profile_id,
      display_name: data.display_name,
      phone: data.phone || data.phone_no || data.mobile_number || '',
      phone_no: data.phone_no || data.phone || data.mobile_number || '',
      mobile_number: data.mobile_number || data.phone || data.phone_no || '',
      dob: data.dob || null,
      gender: data.gender || null,
    };
    setUser(userData);
    localStorage.setItem('df_token', data.token);
    localStorage.setItem('df_user', JSON.stringify(userData));
    return userData;
  }, []);

  const register = useCallback(async (payload) => {
    const data = await apiRegister(payload);
    return data;
  }, []);

  const logout = useCallback(() => {
    setUser(null);
    setToken(null);
    localStorage.removeItem('df_token');
    localStorage.removeItem('df_user');
  }, []);

  const isAuthenticated = !!token && !!user && !isTokenExpired(token);

  const value = {
    user,
    token,
    loading,
    isAuthenticated,
    login,
    register,
    logout,
    setSession,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;
