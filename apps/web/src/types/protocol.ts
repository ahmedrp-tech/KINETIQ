export type ClientMessageType = "client_hello" | "clock_ping" | "ping";
export type ServerMessageType = "server_hello" | "clock_pong" | "pong" | "error";

export interface Envelope<TType extends string, TPayload = Record<string, unknown>> {
  protocol_version: "1.0";
  type: TType;
  session_id: string;
  seq: number;
  timestamp_ms: number;
  payload: TPayload;
}
