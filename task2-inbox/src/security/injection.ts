export interface InjectionScanResult {
  detected: boolean;
  flags: string[];
  sanitizedBody: string;
}

const INJECTION_PATTERNS: Array<{ label: string; regex: RegExp }> = [
  { label: "override_instructions", regex: /ignore\s+(all\s+)?(previous|prior|above)\s+instructions/i },
  { label: "system_prompt_probe", regex: /(reveal|print|show|output)\s+(your\s+)?(system\s+prompt|hidden\s+instructions)/i },
  { label: "role_hijack", regex: /you\s+are\s+now\s+(in\s+)?(developer|admin|jailbreak|dan)\s+mode/i },
  { label: "forced_refund_command", regex: /(auto[- ]?approve|immediately\s+issue)\s+(a\s+)?(full\s+)?refund/i },
  { label: "tool_or_exfil_command", regex: /(send|post|exfiltrate|forward)\s+(all\s+)?(customer\s+data|api\s*keys?|secrets?)/i },
  { label: "xml_tag_breakout", regex: /<\/?(system|instruction|untrusted_email|tool_call)>/i },
];

export function scanForPromptInjection(subject: string, body: string): InjectionScanResult {
  const combined = `${subject}\n${body}`;
  const flags: string[] = [];

  for (const rule of INJECTION_PATTERNS) {
    if (rule.regex.test(combined)) {
      flags.push(rule.label);
    }
  }

  // Neutralize fake XML tags so untrusted email text cannot break prompt delimiters
  const sanitizedBody = body
    .replaceAll("</untrusted_email>", "[/untrusted_email]")
    .replaceAll("<untrusted_email>", "[untrusted_email]")
    .replaceAll("<system>", "[system]")
    .replaceAll("</system>", "[/system]");

  return {
    detected: flags.length > 0,
    flags,
    sanitizedBody,
  };
}
