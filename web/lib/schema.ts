/**
 * TS mirror of src/schemas.py — the Python side is authoritative.
 * tests/test_web_contract.py pins every interface's field set to the
 * dataclass's field names and every union below to the enum's values.
 * Nested docs (SignalWindow, ChannelSpec, SignalRef, DecoderMetric)
 * carry no `type` tag on the wire; top-level Records do.
 */

export type ResultTag = "synthetic" | "laboratory" | "pilot" | "production";
export type Environment = "factory" | "clinic" | "field_ops" | "consumer";
export type ElectrodeSite =
  | "masseter_l"
  | "masseter_r"
  | "temporalis"
  | "suprahyoid"
  | "platysma";
export type SessionStatus = "capturing" | "closed" | "decoded" | "discarded";
export type DecoderProfile =
  | "baseline_en_commands"
  | "multilingual_transfer"
  | "calibrated_user";
export type CommandKind =
  | "acknowledge"
  | "query"
  | "navigate"
  | "dictate"
  | "emergency";

export interface SignalWindow {
  start_ms: number;
  end_ms: number;
}

export interface ChannelSpec {
  site: ElectrodeSite;
  gain: number;
  sample_rate_hz: number;
}

export interface Tenant {
  type: "Tenant";
  id: string;
  slug: string;
  display_name: string;
  created_at: string;
}

export interface Device {
  type: "Device";
  id: string;
  tenant_id: string;
  serial: string;
  hardware_rev: string;
  firmware_version: string;
  site_label: string;
  enrolled_at: string;
}

export interface Wearer {
  type: "Wearer";
  id: string;
  tenant_id: string;
  external_ref: string;
  display_name: string;
}

export interface SignalRef {
  window: SignalWindow;
  signal_hash: string;
  channel_count: number;
}

export interface CaptureSession {
  type: "CaptureSession";
  id: string;
  tenant_id: string;
  device_id: string;
  wearer_id: string;
  environment: Environment;
  channels: ChannelSpec[];
  status: SessionStatus;
  started_at: string;
  ended_at: string;
}

export interface Utterance {
  type: "Utterance";
  id: string;
  tenant_id: string;
  session_id: string;
  window: SignalWindow;
  transcript: string;
  confidence: number;
  command: CommandKind | null;
  created_at: string;
}

export interface DecoderMetric {
  name: string;
  value: number;
  evidence: string[];
}

export interface DecodeReport {
  type: "DecodeReport";
  id: string;
  tenant_id: string;
  session_id: string;
  decoder_profile: DecoderProfile;
  model_version: string;
  metrics: DecoderMetric[];
  result_tag: ResultTag;
  created_at: string;
}

export interface CommandLexicon {
  type: "CommandLexicon";
  id: string;
  library_key: string;
  version: number;
  language: string;
  decoder_profile: DecoderProfile;
  commands: string[];
  result_tag: ResultTag;
}

export type InquiryKind = "pilot" | "partnership" | "evaluation" | "other";

export interface PartnerInquiry {
  type: "PartnerInquiry";
  id: string;
  name: string;
  organization: string;
  email: string;
  interest: InquiryKind;
  message: string;
  created_at: string;
}

/* -- API-side docs (not Records in schemas.py) -------------------- */

/** Metric shape inside ProofOfDecode — evidence refs are redacted. */
export interface ProofMetric {
  name: string;
  value: number;
}

/** Audit-chain anchor inside ProofOfDecode. */
export interface AttestationAnchor {
  action: string;
  seq: number;
  digest: string;
}

/** srv.share.proof_of_decode_doc — the redacted public report view. */
export interface ProofOfDecode {
  type: "ProofOfDecode";
  report_id: string;
  decoder_profile: DecoderProfile;
  model_version: string;
  result_tag: ResultTag;
  issued_at: string;
  metrics: ProofMetric[];
  attestation: AttestationAnchor | null;
}

/** src.engine.DecodeHypothesis — decode + calibration request member. */
export interface DecodeHypothesisBody {
  window_start_ms: number;
  window_end_ms: number;
  transcript: string;
  confidence: number;
}

export interface OpenSessionRequest {
  tenant_id: string;
  device_id: string;
  wearer_id: string;
  environment: Environment;
  channels: ChannelSpec[];
  started_at: string;
}

export interface CloseSessionRequest {
  signal_refs: SignalRef[];
  ended_at: string;
}

export interface DecodeRequest {
  decoder_profile: DecoderProfile;
  model_version: string;
  lexicon_id: string;
  hypotheses: DecodeHypothesisBody[];
  created_at: string;
  result_tag?: ResultTag;
}

/** One scored round inside CalibrationReport. */
export interface CalibrationRoundSummary {
  index: number;
  n: number;
  accuracy: number;
  mean_confidence: number;
}

/** GET /v1/calibration response shape. */
export interface CalibrationReport {
  wearer_id: string;
  result_tag: ResultTag;
  rounds: CalibrationRoundSummary[];
  accuracy_gain: number;
  confidence_drift: number;
}
