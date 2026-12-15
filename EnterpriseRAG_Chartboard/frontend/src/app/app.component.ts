import { CommonModule } from '@angular/common';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { AuthService } from './auth.service';
import { ChatApiService, ChatMessage, ChartSpec, Conversation } from './chat-api.service';
import { ChartViewComponent } from './chart-view.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule, MatButtonModule, MatIconModule, MatProgressSpinnerModule, ChartViewComponent],
  template: `
    <section class="login-screen" *ngIf="!auth.current">
      <form class="login-card" (ngSubmit)="login()">
        <div class="logo">N</div><p class="eyebrow">ENTERPRISE KNOWLEDGE</p>
        <h1>Welcome back</h1><p class="muted">Sign in to your secure workspace.</p>
        <label>Username<input name="username" [(ngModel)]="username" autocomplete="username" required></label>
        <label>Password<input name="password" [(ngModel)]="password" type="password" autocomplete="current-password" required></label>
        <div class="error" *ngIf="errorMessage">{{ errorMessage }}</div>
        <button class="primary login-button" [disabled]="busy || !username || !password">Sign in</button>
        <small>Access is provisioned by your workspace administrator.</small>
      </form>
    </section>
    <div class="shell" *ngIf="auth.current">
      <aside class="sidebar">
        <div class="brand"><div class="logo">N</div><div><strong>Northstar</strong><small>INTELLIGENCE</small></div></div>
        <button class="primary new-chat" (click)="newChat()"><mat-icon>add</mat-icon> New conversation</button>
        <p class="nav-label">WORKSPACE</p><button class="nav-item active"><mat-icon>chat_bubble_outline</mat-icon> AI Assistant</button>
        <div class="history-heading"><span class="nav-label">RECENT</span><button aria-label="Refresh history" (click)="loadHistory()"><mat-icon>refresh</mat-icon></button></div>
        <button class="history-item" *ngFor="let item of history" (click)="openConversation(item)">{{ item.title }}</button>
        <div class="bottom"><p class="secure"><mat-icon>verified_user</mat-icon> Private workspace</p><button class="account" (click)="logout()"><span class="avatar">{{ auth.current.username.slice(0, 1).toUpperCase() }}</span>{{ auth.current.username }} · Sign out</button></div>
      </aside>
      <main class="main">
        <header class="topbar"><span>Workspace　/　<strong>AI Assistant</strong></span><span class="operational">● &nbsp;All systems operational</span></header>
        <section class="content">
          <div class="welcome" *ngIf="messages.length === 0">
            <p class="eyebrow">✦ &nbsp;YOUR ENTERPRISE KNOWLEDGE, CONNECTED</p>
            <h1>Good {{ greeting }},<br><span>how can I help?</span></h1>
            <p class="muted">Ask a question across your organization’s documents and data.<br>Answers are grounded in your knowledge base.</p>
            <div class="suggestions">
              <button (click)="suggest('Summarize key business priorities in our documents')"><b>✧ &nbsp;Strategic overview</b><small>Summarize key business priorities</small></button>
              <button (click)="suggest('Compare the latest quarterly performance metrics')"><b>▥ &nbsp;Explore performance</b><small>Compare quarterly metrics</small></button>
              <button (click)="suggest('What are the main risks and recommended mitigations?')"><b>✺ &nbsp;Find insights</b><small>Surface risks and opportunities</small></button>
            </div>
          </div>
          <div class="conversation" *ngIf="messages.length">
            <article class="message" *ngFor="let message of messages; let i = index">
              <div class="message-icon">{{ message.role === 'user' ? auth.current.username.slice(0, 1).toUpperCase() : '✦' }}</div>
              <div class="message-content"><strong>{{ message.role === 'user' ? 'You' : 'Northstar AI' }}</strong><p>{{ message.content }}</p><app-chart-view *ngIf="charts[i]" [spec]="charts[i]"></app-chart-view></div>
            </article>
            <div class="thinking" *ngIf="busy"><mat-spinner diameter="18"></mat-spinner> Searching your knowledge base…</div>
          </div>
          <div class="composer-wrap">
            <div class="error" *ngIf="errorMessage">{{ errorMessage }}</div><p class="upload-status" *ngIf="uploadNotice">{{ uploadNotice }}</p>
            <div class="composer"><textarea [(ngModel)]="draft" (keydown)="onKeydown($event)" [disabled]="busy" placeholder="Ask anything about your organization..." aria-label="Message"></textarea>
              <div class="tools"><label class="attach" title="Upload PDF, DOCX, or XLSX">📎<input type="file" accept=".pdf,.docx,.xlsx" (change)="upload($event)" hidden></label><small>Enterprise search · answers cite your sources</small><button class="send" (click)="send()" [disabled]="busy || !draft.trim()" aria-label="Send">↑</button></div>
            </div><p class="disclaimer">🔒 Your data stays within your organization’s secure environment</p>
          </div>
        </section>
      </main>
    </div>
  `,
})
export class AppComponent {
  username = '';
  password = '';
  draft = '';
  messages: ChatMessage[] = [];
  history: Conversation[] = [];
  charts: Record<number, ChartSpec> = {};
  conversationId: string | null = null;
  busy = false;
  errorMessage = '';
  uploadNotice = '';

  constructor(readonly auth: AuthService, private readonly api: ChatApiService) {}

  get greeting(): string {
    const hour = new Date().getHours();
    return hour < 12 ? 'morning' : hour < 18 ? 'afternoon' : 'evening';
  }

  async login(): Promise<void> {
    this.busy = true;
    this.errorMessage = '';
    try { await this.auth.login(this.username, this.password); this.password = ''; await this.loadHistory(); }
    catch (error) { this.errorMessage = error instanceof Error ? error.message : 'Sign in failed.'; }
    finally { this.busy = false; }
  }

  logout(): void { this.auth.logout(); this.history = []; this.newChat(); }
  newChat(): void { this.messages = []; this.charts = {}; this.conversationId = null; this.errorMessage = ''; this.uploadNotice = ''; }
  suggest(text: string): void { this.draft = text; void this.send(); }
  onKeydown(event: KeyboardEvent): void { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void this.send(); } }

  async loadHistory(): Promise<void> {
    try { this.history = await this.api.conversations(); }
    catch (error) { this.showError(error); }
  }

  async openConversation(item: Conversation): Promise<void> {
    try {
      const loaded = await this.api.loadConversation(item.id);
      this.conversationId = loaded.id;
      this.messages = loaded.messages;
      this.charts = {};
    } catch (error) { this.showError(error); }
  }

  async send(): Promise<void> {
    const question = this.draft.trim();
    if (!question || this.busy) return;
    this.draft = '';
    this.errorMessage = '';
    this.messages = [...this.messages,
      { role: 'user', content: question, created_at: new Date().toISOString() },
      { role: 'assistant', content: '', created_at: new Date().toISOString() }];
    const answerIndex = this.messages.length - 1;
    this.busy = true;
    try {
      await this.api.stream(question, this.conversationId,
        text => this.messages[answerIndex].content += text,
        chart => this.charts[answerIndex] = chart,
        id => this.conversationId = id);
      await this.loadHistory();
    } catch (error) { this.showError(error); }
    finally { this.busy = false; }
  }

  async upload(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    this.uploadNotice = `Indexing ${file.name}…`;
    this.errorMessage = '';
    try {
      const result = await this.api.upload(file);
      this.uploadNotice = `${result.filename} indexed (${result.chunks_indexed} passages).`;
    } catch (error) { this.uploadNotice = ''; this.showError(error); }
    finally { input.value = ''; }
  }

  private showError(error: unknown): void { this.errorMessage = error instanceof Error ? error.message : 'Something went wrong.'; }
}
