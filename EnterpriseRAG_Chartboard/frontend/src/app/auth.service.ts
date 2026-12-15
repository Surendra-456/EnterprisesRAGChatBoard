import { Injectable } from '@angular/core';

export interface AuthSession {
  access_token: string;
  token_type: string;
  expires_in: number;
  username: string;
  roles: string[];
}

@Injectable({ providedIn: 'root' })
export class AuthService {
  private session: AuthSession | null = null;

  get current(): AuthSession | null { return this.session; }

  async login(username: string, password: string): Promise<void> {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null) as { detail?: string } | null;
      throw new Error(body?.detail ?? `Login failed (${response.status})`);
    }
    this.session = await response.json() as AuthSession;
  }

  logout(): void { this.session = null; }

  async authorizedFetch(url: string, init: RequestInit = {}): Promise<Response> {
    if (!this.session) throw new Error('Sign in to continue.');
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${this.session.access_token}`);
    return fetch(url, { ...init, headers });
  }
}
