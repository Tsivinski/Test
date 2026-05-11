/** Единая работа с токенами: localStorage при «Запомнить», иначе sessionStorage */

const ACCESS = 'access_token';
const REFRESH = 'refresh_token';

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS) || sessionStorage.getItem(ACCESS);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH) || sessionStorage.getItem(REFRESH);
}

export function setTokens(access: string, refresh: string, persist: boolean): void {
  clearTokens();
  const storage = persist ? localStorage : sessionStorage;
  storage.setItem(ACCESS, access);
  storage.setItem(REFRESH, refresh);
}

/** После refresh — пишем в тот же storage, откуда взяли refresh */
export function setTokensFromRefresh(access: string, refresh: string): void {
  if (localStorage.getItem(REFRESH)) {
    localStorage.setItem(ACCESS, access);
    localStorage.setItem(REFRESH, refresh);
  } else {
    sessionStorage.setItem(ACCESS, access);
    sessionStorage.setItem(REFRESH, refresh);
  }
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS);
  localStorage.removeItem(REFRESH);
  sessionStorage.removeItem(ACCESS);
  sessionStorage.removeItem(REFRESH);
}
