/**
 * Bulk via Celery (202 + poll) com fallback para endpoint síncrono se fila indisponível (503).
 */

/** Chave por gesto (clique): reenvios com o mesmo valor reutilizam task_id no servidor (24h). */
export function newBulkIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `k_${Date.now()}_${Math.random().toString(36).slice(2, 14)}`;
}

const POLL_MS = 1200;
const POLL_MAX = 120;

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

/** Estado devolvido pelo poll de `GET /tasks/{id}` (progresso vindo do worker Celery). */
export type BulkTaskPollSnapshot = {
  state: string;
  progress: number | null;
  current: number | null;
  total: number | null;
};

export async function postCampaignBulkWithQueue(options: {
  headers: Record<string, string>;
  body: Record<string, unknown>;
  userId: string;
  /** Opcional: mesmo valor em reenvios evita fila duplicada (24h no servidor). */
  idempotencyKey?: string;
  /** Chamado a cada poll quando a fila async está ativa (progress 0–100). */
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
  const { task_id } = (await res.json()) as { task_id: string };
  const q = `user_id=${encodeURIComponent(userId)}`;

  for (let i = 0; i < POLL_MAX; i++) {
    await sleep(POLL_MS);
    const tr = await fetch(`/api/nexus/tasks/${encodeURIComponent(task_id)}?${q}`, {
      headers: { ...auth },
    });
    if (!tr.ok) throw new Error(await tr.text());
    const j = (await tr.json()) as {
      state: string;
      result?: { ok: number; total: number; results: unknown[] };
      error?: string | null;
      progress?: number | null;
      current?: number | null;
      total?: number | null;
    };
    onProgress?.({
      state: j.state,
      progress: typeof j.progress === "number" ? j.progress : null,
      current: typeof j.current === "number" ? j.current : null,
      total: typeof j.total === "number" ? j.total : null,
    });
    if (j.state === "SUCCESS") {
      if (!j.result) throw new Error("Tarefa concluída sem resultado.");
      return j.result;
    }
    if (j.state === "FAILURE") {
      throw new Error(j.error || "Tarefa falhou.");
    }
  }
  throw new Error("Timeout a aguardar a tarefa em fila.");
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
  const { task_id } = (await res.json()) as { task_id: string };
  const q = `user_id=${encodeURIComponent(userId)}`;

  for (let i = 0; i < POLL_MAX; i++) {
    await sleep(POLL_MS);
    const tr = await fetch(`/api/nexus/tasks/${encodeURIComponent(task_id)}?${q}`, {
      headers: { ...auth },
    });
    if (!tr.ok) throw new Error(await tr.text());
    const j = (await tr.json()) as {
      state: string;
      result?: {
        ok: number;
        total: number;
        results: {
          campaign_id: number;
          success: boolean;
          error?: string | null;
          marketplaces_attempted?: number;
          marketplaces_ok?: number;
        }[];
      };
      error?: string | null;
      progress?: number | null;
      current?: number | null;
      total?: number | null;
    };
    onProgress?.({
      state: j.state,
      progress: typeof j.progress === "number" ? j.progress : null,
      current: typeof j.current === "number" ? j.current : null,
      total: typeof j.total === "number" ? j.total : null,
    });
    if (j.state === "SUCCESS") {
      if (!j.result) throw new Error("Tarefa concluída sem resultado.");
      return j.result;
    }
    if (j.state === "FAILURE") {
      throw new Error(j.error || "Tarefa falhou.");
    }
  }
  throw new Error("Timeout a aguardar a tarefa em fila.");
}
