/**
 * Client-side capture helpers — the console's write path.
 *
 * Raw EMG frames never leave the browser: SignalRefAccumulator hashes
 * each captured window to a SignalRef (SHA-256 of frame bytes) — the
 * same hash-reference rule the engine enforces on the Python side.
 */
import type {
  CaptureSession,
  ChannelSpec,
  CloseSessionRequest,
  DecodeHypothesisBody,
  DecodeRequest,
  DecoderProfile,
  Environment,
  OpenSessionRequest,
  ResultTag,
  SignalRef,
} from "./schema";

/** The shipping 4-electrode jaw/neck layout (ElectrodeSite coverage). */
export const DEFAULT_CHANNELS: ChannelSpec[] = [
  { site: "masseter_l", gain: 1.0, sample_rate_hz: 1000 },
  { site: "masseter_r", gain: 1.0, sample_rate_hz: 1000 },
  { site: "temporalis", gain: 1.5, sample_rate_hz: 1000 },
  { site: "suprahyoid", gain: 2.0, sample_rate_hz: 1000 },
];

async function sha256Hex(data: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest(
    "SHA-256",
    data as BufferSource,
  );
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export class SignalRefAccumulator {
  private refs: SignalRef[] = [];
  private channelCount: number;

  constructor(channelCount = DEFAULT_CHANNELS.length) {
    this.channelCount = channelCount;
  }

  /** Record one captured window of raw frames as a hashed SignalRef. */
  async addWindow(
    startMs: number,
    endMs: number,
    frames: Uint8Array,
  ): Promise<SignalRef> {
    const ref: SignalRef = {
      window: { start_ms: startMs, end_ms: endMs },
      signal_hash: await sha256Hex(frames),
      channel_count: this.channelCount,
    };
    this.refs.push(ref);
    return ref;
  }

  build(endedAt: string): CloseSessionRequest {
    return { signal_refs: this.refs, ended_at: endedAt };
  }
}

export function buildOpenSession(
  tenantId: string,
  deviceId: string,
  wearerId: string,
  environment: Environment,
  startedAt: string,
  channels: ChannelSpec[] = DEFAULT_CHANNELS,
): OpenSessionRequest {
  return {
    tenant_id: tenantId,
    device_id: deviceId,
    wearer_id: wearerId,
    environment,
    channels,
    started_at: startedAt,
  };
}

export function buildDecodeRequest(
  decoderProfile: DecoderProfile,
  modelVersion: string,
  lexiconId: string,
  hypotheses: DecodeHypothesisBody[],
  createdAt: string,
  resultTag: ResultTag = "synthetic",
): DecodeRequest {
  return {
    decoder_profile: decoderProfile,
    model_version: modelVersion,
    lexicon_id: lexiconId,
    hypotheses,
    created_at: createdAt,
    result_tag: resultTag,
  };
}

/** Deterministic demo frames for a window — same bytes, same hash. */
export function demoFrames(
  windowStartMs: number,
  channelCount = DEFAULT_CHANNELS.length,
): Uint8Array {
  const frames = new Uint8Array(64);
  for (let i = 0; i < frames.length; i++) {
    frames[i] = (windowStartMs + i * 31 + channelCount * 7) % 251;
  }
  return frames;
}

/** The CaptureSession wire doc the console renders after open. */
export function sessionDoc(
  id: string,
  req: OpenSessionRequest,
  status: CaptureSession["status"] = "capturing",
): CaptureSession {
  return {
    type: "CaptureSession",
    id,
    tenant_id: req.tenant_id,
    device_id: req.device_id,
    wearer_id: req.wearer_id,
    environment: req.environment,
    channels: req.channels,
    status,
    started_at: req.started_at,
    ended_at: "",
  };
}
