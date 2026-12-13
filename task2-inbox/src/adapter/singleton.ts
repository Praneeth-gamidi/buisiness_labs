import { LocalInboxAdapter } from "./local";
import { setModelLogSink } from "../model_logging";

let singletonAdapter: LocalInboxAdapter | null = null;

export function getInboxAdapter(): LocalInboxAdapter {
  if (!singletonAdapter) {
    singletonAdapter = new LocalInboxAdapter();
    setModelLogSink((entry) => singletonAdapter!.saveModelLog(entry));
  }
  return singletonAdapter;
}
