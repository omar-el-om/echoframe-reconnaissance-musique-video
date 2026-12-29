import { Platform } from "react-native";

export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export interface Match {
  media_id: number;
  title: string;
  author: string;
  source_url: string | null;
  duration_s: number;
  position_s: number;
  confidence: number;
  framing: string | null;
}

export interface IdentifyResult {
  matched: boolean;
  music: Match | null;
  video: Match | null;
  timings: Record<string, number>;
}

export interface Clip {
  uri: string;
  name: string;
  type: string;
}

interface JobStatus {
  status: "queued" | "running" | "done" | "failed";
  result: IdentifyResult | null;
  error: string | null;
}

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** XMLHttpRequest plutôt que fetch : il envoie un fichier local et indique la progression. */
async function upload(clip: Clip, onProgress: (ratio: number) => void): Promise<string> {
  const form = new FormData();
  if (Platform.OS === "web") {
    form.append("file", await (await fetch(clip.uri)).blob(), clip.name);
  } else {
    // React Native accepte cet objet et lit le fichier lui-même, sans le charger en mémoire.
    form.append("file", clip as unknown as Blob);
  }
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `${API_URL}/v1/identify`);
    request.timeout = 60_000;
    request.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    request.onerror = () => reject(new Error(`Serveur injoignable : ${API_URL}`));
    request.ontimeout = () => reject(new Error("L'envoi a pris trop de temps."));
    request.onload = () => {
      let body: { job_id?: string; detail?: unknown } = {};
      try {
        body = JSON.parse(request.responseText);
      } catch {
        // Réponse qui n'est pas du JSON : traitée comme une erreur juste après.
      }
      if (request.status === 202 && body.job_id) resolve(body.job_id);
      else reject(new Error(typeof body.detail === "string" ? body.detail : "L'envoi a échoué."));
    };
    request.send(form);
  });
}

export async function identify(clip: Clip, onProgress: (ratio: number) => void): Promise<IdentifyResult> {
  const id = await upload(clip, onProgress);
  for (let i = 0; i < 60; i++) {
    const response = await fetch(`${API_URL}/v1/jobs/${id}`);
    if (!response.ok) throw new Error("Le résultat n'est plus disponible.");
    const job = (await response.json()) as JobStatus;
    if (job.status === "done" && job.result) return job.result;
    if (job.status === "failed") throw new Error(job.error ?? "La recherche a échoué.");
    await wait(i < 10 ? 250 : 1000);
  }
  throw new Error("La recherche prend trop de temps.");
}
