export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface Trader {
  id: string;
  phone_hash: string;
  name: string;
  language: string;
  business_type: string;
  consent_opt_in: boolean;
  consent_lender_share: boolean;
  created_at: string;
}

export interface Transaction {
  id: string;
  trader_id: string;
  source_message_id: string | null;
  tx_type: "sale" | "purchase" | "expense" | "loan_in" | "loan_out";
  item: string;
  quantity: number | null;
  amount: string;
  currency: "USD" | "ZiG";
  counterparty: string | null;
  confidence: number;
  is_edited: boolean;
  occurred_at: string;
}

export interface DailyChartPoint {
  date: string;
  income_usd: number;
  expenses_usd: number;
  net_usd: number;
}

export interface DashboardSummary {
  trader: Trader;
  total_income_usd: number;
  total_expenses_usd: number;
  net_usd: number;
  total_income_zig: number;
  total_expenses_zig: number;
  net_zig: number;
  transaction_count: number;
  active_trading_days: number;
  daily_series: DailyChartPoint[];
  insights: string[];
}

export interface ChatMessage {
  id: string;
  channel: string;
  direction: "inbound" | "outbound";
  raw_text: string;
  was_voice_note: boolean;
  language_detected: string;
  created_at: string;
}

export interface Statement {
  id: string;
  trader_id: string;
  period_start: string;
  period_end: string;
  total_income_usd: string;
  total_expenses_usd: string;
  net_usd: string;
  active_trading_days: number;
  share_token: string;
  share_expires_at: string;
}

export interface WebChatResponse {
  reply: string;
  trader_id: string | null;
  recorded_transaction_ids: string[];
  statement_id: string | null;
  share_token: string | null;
  blocked_for_safety: boolean;
  needs_clarification: boolean;
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listTraders: () => fetchJson<Trader[]>("/api/traders"),
  getSummary: (traderId: string) => fetchJson<DashboardSummary>(`/api/traders/${traderId}/summary`),
  listTransactions: (traderId: string) =>
    fetchJson<Transaction[]>(`/api/traders/${traderId}/transactions?limit=100`),
  listMessages: (traderId: string) =>
    fetchJson<ChatMessage[]>(`/api/traders/${traderId}/messages?limit=60`),
  deleteTransaction: async (txId: string) => {
    const res = await fetch(`${API_URL}/api/transactions/${txId}`, { method: "DELETE" });
    if (!res.ok) throw new Error(`Failed to delete transaction (${res.status})`);
  },
  createStatement: (traderId: string) =>
    fetchJson<Statement>(`/api/traders/${traderId}/statements`, { method: "POST" }),
  sendWebChat: (phone: string, text: string, consentAccepted = true) =>
    fetchJson<WebChatResponse>("/channels/webchat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        phone,
        text,
        trader_name: "Mai Chipo's Market Stall",
        consent_accepted: consentAccepted,
      }),
    }),
  sendVoiceSample: async (phone: string, sampleTag = "shona") => {
    const form = new FormData();
    form.append("phone", phone);
    form.append("trader_name", "Mai Chipo's Market Stall");
    form.append("consent_accepted", "true");
    form.append(
      "audio",
      new Blob([`${sampleTag}-demo-voice-note`], { type: "audio/ogg" }),
      "voice.ogg",
    );
    const res = await fetch(`${API_URL}/channels/webchat/voice`, { method: "POST", body: form });
    if (!res.ok) throw new Error(`Voice upload failed (${res.status})`);
    return res.json() as Promise<WebChatResponse>;
  },
  statementPdfUrl: (statementId: string) => `${API_URL}/api/statements/${statementId}/pdf`,
  sharedPdfUrl: (shareToken: string) => `${API_URL}/api/statements/share/${shareToken}/pdf`,
};
