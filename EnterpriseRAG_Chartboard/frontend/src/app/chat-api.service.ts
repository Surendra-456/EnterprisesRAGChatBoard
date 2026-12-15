import { Injectable } from '@angular/core';
import { AuthService } from './auth.service';

export interface ChartSpec {
  type: 'bar' | 'line' | 'pie' | 'table';
  title: string;
  labels: string[];
  datasets: { label: string; data: (number | string)[] }[];
}

export interface ChatMessage { role: 'user' | 'assistant'; content: string; created_at: string; }
export interface Conversation { id: string; title: string; updated_at: string; }

@Injectable({ providedIn: 'root' })
export class ChatApiService {
  constructor(private readonly auth: AuthService) {}

  async conversations(): Promise<Conversation[]> {
    const response = await this.auth.authorizedFetch('/api/conversations');
    if (!response.ok) throw new Error(`Could not load conversation history (${response.status})`);
    return response.json() as Promise<Conversation[]>;
  }

  async loadConversation(id: string): Promise<{ id: string; title: string; messages: ChatMessage[] }> {
    const response = await this.auth.authorizedFetch(`/api/conversations/${encodeURIComponent(id)}`);
    if (!response.ok) throw new Error(`Could not load conversation (${response.status})`);
    return response.json() as Promise<{ id: string; title: string; messages: ChatMessage[] }>;
  }

  async upload(file: File): Promise<{ filename: string; chunks_indexed: number }> {
    const body = new FormData();
    body.append('file', file);
    const response = await this.auth.authorizedFetch('/api/documents', { method: 'POST', body });
    if (!response.ok) throw new Error(await this.error(response));
    return response.json() as Promise<{ filename: string; chunks_indexed: number }>;
  }

  async stream(
    message: string,
    conversationId: string | null,
    receiveToken: (text: string) => void,
    receiveChart: (chart: ChartSpec) => void,
    complete: (id: string) => void,
  ): Promise<void> {
    const response = await this.auth.authorizedFetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, conversation_id: conversationId }),
    });
    if (!response.ok || !response.body) throw new Error(await this.error(response));
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let end = buffer.indexOf('\n\n');
      while (end !== -1) {
        this.processEvent(buffer.slice(0, end), receiveToken, receiveChart, complete);
        buffer = buffer.slice(end + 2);
        end = buffer.indexOf('\n\n');
      }
    }
    if (buffer.trim()) this.processEvent(buffer, receiveToken, receiveChart, complete);
  }

  private processEvent(
    raw: string,
    receiveToken: (text: string) => void,
    receiveChart: (chart: ChartSpec) => void,
    complete: (id: string) => void,
  ): void {
    const event = raw.split('\n').find(line => line.startsWith('event:'))?.slice(6).trim();
    const payload = raw.split('\n').find(line => line.startsWith('data:'))?.slice(5).trim();
    if (!event || !payload) return;
    const data: unknown = JSON.parse(payload);
    if (event === 'token') receiveToken((data as { text: string }).text);
    else if (event === 'chart') receiveChart(data as ChartSpec);
    else if (event === 'done') complete((data as { conversation_id: string }).conversation_id);
    else if (event === 'error') throw new Error((data as { message: string }).message);
  }

  private async error(response: Response): Promise<string> {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    return body?.detail ?? `Request failed (${response.status})`;
  }
}
