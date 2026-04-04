/**
 * Celery async no browser: 202 + SSE em `/tasks/{id}/events` (bulk publish/generate, imagens DALL·E), com fallback
 * ao endpoint síncrono quando a fila devolve 503.
 *
 * Resiliência: reconexão com backoff; após TIMEOUT do SSE, GET /tasks/{id} final evita falso “limbo”.
 */

/** Chave por gesto (clique): reenvios com o mesmo valor reutilizam task_id no servidor (24h). */
export function newBulkIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `k_${Date.now()}_${Math.random().toString(36).slice(2, 14)}`;
}

const DEFAULT_SSE_MAX_SEC = 2700;
const MAX_SSE_CONNECT_ATTEMPTS = 4; // 1ª ligação + 3 reconexões
const SSE_BACKOFF_BASE_MS = 2000;

function sseConfiguredMaxSec(): number {
  const raw =
    typeof process !== "undefined" ? process.env.NEXT_PUBLIC_NEXUS_TASK_SSE_MAX_SEC : undefined;
  const n = raw ? Number.parseInt(raw, 10) : NaN;
  if (Number.isFinite(n) && n >= 60) return Math.min(n, 7200);
  return DEFAULT_SSE_MAX_SEC;
}

function userFacingSseTimeoutMessage(): string {
  const min = Math.max(1, Math.round(sseConfiguredMaxSec() / 60));
  return (
    `O tempo máximo da sessão em tempo real (~${min} min) foi ultrapassado. ` +
    "A tarefa pode ainda estar a correr: vê o resumo no feed do dashboard (Supabase activity_logs) ou tenta mais tarde."
  );
}

/** Estado vindo dos eventos SSE (equivalente ao antigo poll `GET /tasks/{id}`). */
export type BulkTaskPollSnapshot = {
  state: string;
  progress: number | null;
  current: number | null;
  total: number | null;
};

type TaskSsePayload = {
  state: string;
  result?: unknown;
  error?: string | null;
  progress?: number | null;
  current?: number | null;
  total?: number | null;
};

function sleep(ms: number) {
  return new Promise<void>((r) => setTimeout(r, ms));
}

function parseSseDataBlocks(buffer: string): { events: string[]; rest: string } {
  const parts = buffer.split(/\r?\n\r?\n/);
  const rest = parts.pop() ?? "";
  const events: string[] = [];
  for (const block of parts) {
    if (!block.trim()) continue;
    const dataLines: string[] = [];
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }
    if (dataLines.length) events.push(dataLines.join("\n"));
  }
  return { events, rest };
}

async function fetchTaskStatusOnce(
  taskId: string,
  headers: Record<string, string>,
  userId: string,
): Promise<TaskSsePayload> {
  const q = `user_id=${encodeURIComponent(userId)}`;
  const tr = await fetch(`/api/nexus/tasks/${encodeURIComponent(taskId)}?${q}`, {
    headers: { ...headers },
  });
  if (!tr.ok) throw new Error(await tr.text());
  return tr.json() as Promise<TaskSsePayload>;
}

/** Após TIMEOUT no SSE: estado definitivo se a tarefa já terminou; senão mensagem do API ou texto alinhado ao orçamento. */
async function resolveAfterSseTimeout(
  taskId: string,
  headers: Record<string, string>,
  userId: string,
  sseTimeoutDetail?: string | null,
): Promise<TaskSsePayload> {
  const final = await fetchTaskStatusOnce(taskId, headers, userId);
  if (final.state === "SUCCESS" || final.state === "FAILURE") return final;
  const hint = (sseTimeoutDetail && sseTimeoutDetail.trim()) || userFacingSseTimeoutMessage();
  throw new Error(hint);
}

function emitProgress(onProgress: ((snap: BulkTaskPollSnapshot) => void) | undefined, j: TaskSsePayload) {
  onProgress?.({
    state: j.state,
    progress: typeof j.progress === "number" ? j.progress : null,
    current: typeof j.current === "number" ? j.current : null,
    total: typeof j.total === "number" ? j.total : null,
  });
}

/**
 * Uma ligação SSE até estado terminal, TIMEOUT do servidor, ou fim prematuro do stream (null = reconectar).
 */
async function readOneSseConnection(options: {
  url: string;
  headers: Record<string, string>;
  onProgress?: (snap: BulkTaskPollSnapshot) => void;
}): Promise<TaskSsePayload | null> {
  const { url, headers, onProgress } = options;
  const res = await fetch(url, {
    method: "GET",
    headers: {
      Accept: "text/event-stream",
      ...headers,
    },
  });
  if (!res.ok) throw new Error(await res.text());

  const reader = res.body?.getReader();
  if (!reader) throw new Error("Resposta SSE sem corpo utilizável.");

  const dec = new TextDecoder();
  let buf = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return null;
      buf += dec.decode(value, { stream: true });
      const { events, rest } = parseSseDataBlocks(buf);
      buf = rest;

      for (const raw of events) {
        let j: TaskSsePayload;
        try {
          j = JSON.parse(raw) as TaskSsePayload;
        } catch {
          continue;
        }
        emitProgress(onProgress, j);
        if (j.state === "SUCCESS" || j.state === "FAILURE" || j.state === "TIMEOUT") {
          return j;
        }
      }
    }
  } finally {
    try {
      await reader.cancel();
    } catch {
      /* ignore */
    }
  }
}

async function consumeTaskStatusSse(options: {
  taskId: string;
  streamPath: string;
  headers: Record<string, string>;
  userId: string;
  onProgress?: (snap: BulkTaskPollSnapshot) => void;
}): Promise<TaskSsePayload> {
  const { taskId, streamPath, headers, userId, onProgress } = options;
  const q = `user_id=${encodeURIComponent(userId)}`;
  const path = streamPath.startsWith("/") ? streamPath : `/${streamPath}`;
  const url = `/api/nexus${path}?${q}`;

  let lastError: unknown = null;

  for (let attempt = 0; attempt < MAX_SSE_CONNECT_ATTEMPTS; attempt++) {
    if (attempt > 0) {
      await sleep(SSE_BACKOFF_BASE_MS * attempt);
    }
    try {
      const j = await readOneSseConnection({ url, headers, onProgress });
      if (j === null) {
        lastError = new Error("Ligação SSE terminou sem estado final.");
        continue;
      }
      if (j.state === "TIMEOUT") {
        return resolveAfterSseTimeout(taskId, headers, userId, j.error);
      }
      return j;
    } catch (e) {
      lastError = e;
      continue;
    }
  }

  throw lastError instanceof Error ? lastError : new Error(String(lastError));
}

export async function postCampaignBulkWithQueue(options: {
  headers: Record<string, string>;
  body: Record<string, unknown>;
  userId: string;
  /** Opcional: mesmo valor em reenvios evita fila duplicada (24h no servidor). */
  idempotencyKey?: string;
  /** Chamado quando a fila async envia progresso (0–100). */
  onProgress?: (snap: BulkTaskPollSnapshot) => void;
}): Promise<{ ok: number; total: number; results: unknown[] }> {
  const { headers, body, userId, idempotencyKey, onProgress } = options;
  const auth = { ...headers };
  const payload = { ...body };
  if (!auth.Authorization) payload.user_id = userId;

  const reqHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...auth,
  };
  if (idempotencyKey) reqHeaders["Idempotency-Key"] = idempotencyKey;

  let res = await fetch("/api/nexus/campaign/bulk/async", {
    method: "POST",
    headers: reqHeaders,
    body: JSON.stringify(payload),
  });

  if (res.status === 503) {
    const sync = await fetch("/api/nexus/campaign/bulk", {
      method: "POST",
      headers: reqHeaders,
      body: JSON.stringify(payload),
    });
    if (!sync.ok) throw new Error(await sync.text());
    return sync.json() as Promise<{ ok: number; total: number; results: unknown[] }>;
  }

  if (res.status !== 202) throw new Error(await res.text());
  const accept = (await res.json()) as { task_id: string; stream_path?: string };
  const streamPath = accept.stream_path ?? `/tasks/${accept.task_id}/events`;

  const j = await consumeTaskStatusSse({
    taskId: accept.task_id,
    streamPath,
    headers: auth,
    userId,
    onProgress,
  });

  if (j.state === "SUCCESS") {
    const r = j.result as { ok: number; total: number; results: unknown[] } | undefined;
    if (!r) throw new Error("Tarefa concluída sem resultado.");
    return r;
  }
  throw new Error(j.error || "Tarefa falhou.");
}

export async function postPublishBulkWithQueue(options: {
  headers: Record<string, string>;
  body: Record<string, unknown>;
  userId: string;
  idempotencyKey?: string;
  onProgress?: (snap: BulkTaskPollSnapshot) => void;
}): Promise<{
  ok: number;
  total: number;
  results: {
    campaign_id: number;
    success: boolean;
    error?: string | null;
    marketplaces_attempted?: number;
    marketplaces_ok?: number;
  }[];
}> {
  const { headers, body, userId, idempotencyKey, onProgress } = options;
  const auth = { ...headers };
  const payload = { ...body };
  if (!auth.Authorization) payload.user_id = userId;

  const reqHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...auth,
  };
  if (idempotencyKey) reqHeaders["Idempotency-Key"] = idempotencyKey;

  let res = await fetch("/api/nexus/campaign/publish/bulk/async", {
    method: "POST",
    headers: reqHeaders,
    body: JSON.stringify(payload),
  });

  if (res.status === 503) {
    const sync = await fetch("/api/nexus/campaign/publish/bulk", {
      method: "POST",
      headers: reqHeaders,
      body: JSON.stringify(payload),
    });
    if (!sync.ok) throw new Error(await sync.text());
    return sync.json() as Promise<{
      ok: number;
      total: number;
      results: {
        campaign_id: number;
        success: boolean;
        error?: string | null;
        marketplaces_attempted?: number;
        marketplaces_ok?: number;
      }[];
    }>;
  }

  if (res.status !== 202) throw new Error(await res.text());
  const accept = (await res.json()) as { task_id: string; stream_path?: string };
  const streamPath = accept.stream_path ?? `/tasks/${accept.task_id}/events`;

  const j = await consumeTaskStatusSse({
    taskId: accept.task_id,
    streamPath,
    headers: auth,
    userId,
    onProgress,
  });

  if (j.state === "SUCCESS") {
    const r = j.result as
      | {
          ok: number;
          total: number;
          results: {
            campaign_id: number;
            success: boolean;
            error?: string | null;
            marketplaces_attempted?: number;
            marketplaces_ok?: number;
          }[];
        }
      | undefined;
    if (!r) throw new Error("Tarefa concluída sem resultado.");
    return r;
  }
  throw new Error(j.error || "Tarefa falhou.");
}

/** Resultado alinhado a `GenerateCampaignImagesResponse` (síncrono ou `result` Celery em SUCCESS). */
export type CampaignImagesJobResult = {
  campaign_id: number;
  generated: Record<string, unknown>;
  errors: Record<string, string>;
};

/**
 * Geração DALL·E em fila: POST …/images/generate/async + SSE; 503 → POST síncrono …/images/generate.
 */
export async function postCampaignImagesGenerateWithQueue(options: {
  campaignId: number;
  headers: Record<string, string>;
  userId: string;
  body?: { sins?: string[] };
  /** Opcional: reenvios com o mesmo valor reutilizam task_id no Redis (TTL idempotência / fingerprint). */
  idempotencyKey?: string;
  onProgress?: (snap: BulkTaskPollSnapshot) => void;
}): Promise<CampaignImagesJobResult> {
  const { campaignId, headers, userId, body = {}, idempotencyKey, onProgress } = options;
  const auth = { ...headers };
  const q = `user_id=${encodeURIComponent(userId)}`;
  const base = `/api/nexus/campaign/by-id/${campaignId}/images/generate`;

  const reqHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...auth,
  };
  if (idempotencyKey) reqHeaders["Idempotency-Key"] = idempotencyKey;

  let res = await fetch(`${base}/async?${q}`, {
    method: "POST",
    headers: reqHeaders,
    body: JSON.stringify(body.sins?.length ? { sins: body.sins } : {}),
  });

  if (res.status === 503) {
    const sync = await fetch(`${base}?${q}`, {
      method: "POST",
      headers: reqHeaders,
      body: JSON.stringify(body.sins?.length ? { sins: body.sins } : {}),
    });
    if (!sync.ok) throw new Error(await sync.text());
    return sync.json() as Promise<CampaignImagesJobResult>;
  }

  if (res.status !== 202) throw new Error(await res.text());
  const accept = (await res.json()) as { task_id: string; stream_path?: string };
  const streamPath = accept.stream_path ?? `/tasks/${accept.task_id}/events`;

  const j = await consumeTaskStatusSse({
    taskId: accept.task_id,
    streamPath,
    headers: auth,
    userId,
    onProgress,
  });

  if (j.state === "SUCCESS") {
    const raw = j.result as
      | {
          success?: boolean;
          campaign_id?: number;
          generated?: Record<string, unknown>;
          errors?: Record<string, string>;
        }
      | undefined;
    if (!raw || typeof raw.generated !== "object" || raw.generated === null) {
      throw new Error("Tarefa concluída sem resultado de imagens.");
    }
    return {
      campaign_id: Number(raw.campaign_id ?? campaignId),
      generated: raw.generated,
      errors: raw.errors ?? {},
    };
  }
  throw new Error(j.error || "Tarefa falhou.");
}
