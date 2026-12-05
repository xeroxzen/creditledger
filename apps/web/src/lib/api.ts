export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type TxType = "sale" | "purchase" | "expense" | "loan_in" | "loan_out";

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
  tx_type: TxType;
  item: string;
  quantity: number | null;
  amount: string;
  currency: "USD" | "ZiG";
  counterparty: string | null;
  confidence: number;
  is_edited: boolean;
  occurred_at: string;
}

export interface TransactionUpdate {
  tx_type?: TxType;
  item?: string;
  amount?: string;
  currency?: "USD" | "ZiG";
  counterparty?: string | null;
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

export interface CurrencyTotals {
  income: string;
  outflow: string;
  net: string;
}

/** One calendar month of a trader's ledger, in Harare time. */
export interface MonthSummary {
  month: string;
  label: string;
  entry_count: number;
  active_trading_days: number;
  totals: { USD: CurrencyTotals; ZiG: CurrencyTotals };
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
  /** Not sent by the API yet. Shown in the demo when present. */
  model?: string | null;
  latency_ms?: number | null;
}

/** A chat reply plus how long the round trip took in the browser. */
export interface TimedReply {
  res: WebChatResponse;
  elapsedMs: number;
}

export interface Health {
  status: string;
  service: string;
  llm_provider: string;
}

/**
 * `unreachable` means the request never got an answer (API stopped, wrong port).
 * Otherwise `status` holds the HTTP status the API answered with.
 */
export class ApiError extends Error {
  readonly unreachable: boolean;
  readonly status: number | null;

  constructor(message: string, options: { unreachable?: boolean; status?: number } = {}) {
    super(message);
    this.name = "ApiError";
    this.unreachable = options.unreachable ?? false;
    this.status = options.status ?? null;
  }
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, cache: "no-store" });
  } catch {
    throw new ApiError(`No answer from the API at ${API_URL}`, { unreachable: true });
  }
  if (!res.ok) {
    let detail = "";
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // The body was not JSON. The status code is enough.
    }
    throw new ApiError(detail || `The API answered with status ${res.status}`, {
      status: res.status,
    });
  }
  return res;
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await request(path, init);
  return res.json() as Promise<T>;
}

const JSON_HEADERS = { "Content-Type": "application/json" };

export const DEMO_TRADER_NAME = "Mai Chipo's Market Stall";

/**
 * The API lists traders newest first, so anyone who messages the service would
 * otherwise replace the seeded demo trader on screen. Open on the demo trader
 * when it exists, and on the newest trader when it does not.
 */
export function pickDefaultTrader<T extends { name: string }>(traders: T[]): T | undefined {
  return traders.find((t) => t.name === DEMO_TRADER_NAME) ?? traders[0];
}

export const api = {
  health: () => fetchJson<Health>("/health"),
  listTraders: () => fetchJson<Trader[]>("/api/traders"),
  getSummary: (traderId: string) => fetchJson<DashboardSummary>(`/api/traders/${traderId}/summary`),
  listTransactions: (traderId: string, limit = 500) =>
    fetchJson<Transaction[]>(`/api/traders/${traderId}/transactions?limit=${limit}`),
  listMessages: (traderId: string, limit = 1000) =>
    fetchJson<ChatMessage[]>(`/api/traders/${traderId}/messages?limit=${limit}`),
  updateTransaction: (txId: string, changes: TransactionUpdate) =>
    fetchJson<Transaction>(`/api/transactions/${txId}`, {
      method: "PATCH",
      headers: JSON_HEADERS,
      body: JSON.stringify(changes),
    }),
  deleteTransaction: async (txId: string) => {
    await request(`/api/transactions/${txId}`, { method: "DELETE" });
  },
  /** With ``month`` ("2026-11") the statement covers that calendar month, not the last 30 days. */
  createStatement: (traderId: string, month?: string) =>
    fetchJson<Statement>(
      `/api/traders/${traderId}/statements${month ? `?month=${encodeURIComponent(month)}` : ""}`,
      { method: "POST" },
    ),
  listMonths: (traderId: string) => fetchJson<MonthSummary[]>(`/api/traders/${traderId}/months`),
  ledgerCsvUrl: (traderId: string, month?: string) =>
    `${API_URL}/api/traders/${traderId}/transactions.csv${month ? `?month=${encodeURIComponent(month)}` : ""}`,
  monthsCsvUrl: (traderId: string) => `${API_URL}/api/traders/${traderId}/months.csv`,
  sendWebChat: (phone: string, text: string, consentAccepted = true) =>
    fetchJson<WebChatResponse>("/channels/webchat", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify({
        phone,
        text,
        trader_name: DEMO_TRADER_NAME,
        consent_accepted: consentAccepted,
      }),
    }),
  sendVoiceSample: (phone: string, sampleTag = "shona") => {
    const form = new FormData();
    form.append("phone", phone);
    form.append("trader_name", DEMO_TRADER_NAME);
    form.append("consent_accepted", "true");
    form.append(
      "audio",
      new Blob([`${sampleTag}-demo-voice-note`], { type: "audio/ogg" }),
      "voice.ogg",
    );
    return fetchJson<WebChatResponse>("/channels/webchat/voice", { method: "POST", body: form });
  },
  sendVoiceNote: (phone: string, audio: Blob) => {
    const form = new FormData();
    form.append("phone", phone);
    form.append("trader_name", DEMO_TRADER_NAME);
    form.append("consent_accepted", "true");
    form.append("audio", audio, `voice.${audioExtension(audio.type)}`);
    return fetchJson<WebChatResponse>("/channels/webchat/voice", { method: "POST", body: form });
  },
  statementPdfUrl: (statementId: string) => `${API_URL}/api/statements/${statementId}/pdf`,
  sharedPdfUrl: (shareToken: string) => `${API_URL}/api/statements/share/${shareToken}/pdf`,
};

function audioExtension(mime: string): string {
  if (mime.includes("webm")) return "webm";
  if (mime.includes("mp4") || mime.includes("aac")) return "m4a";
  if (mime.includes("wav")) return "wav";
  return "ogg";
}

export async function timed(send: () => Promise<WebChatResponse>): Promise<TimedReply> {
  const started = performance.now();
  const res = await send();
  return { res, elapsedMs: performance.now() - started };
}

/** The statement endpoint answers with an attachment, so this saves the file and the page stays put. */
export function saveFile(url: string) {
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
}
