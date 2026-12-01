export function formatPKR(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "PKR -";
  }
  const trimmed = value.trim();
  const isNegative = trimmed.startsWith("-");
  const unsigned = isNegative ? trimmed.slice(1) : trimmed;
  const [intPartRaw, decPartRaw] = unsigned.split(".");
  if (!intPartRaw || !/^\d+$/.test(intPartRaw)) {
    return `PKR ${trimmed}`;
  }
  if (decPartRaw !== undefined && !/^\d+$/.test(decPartRaw)) {
    return `PKR ${trimmed}`;
  }
  const formattedInt = BigInt(intPartRaw).toLocaleString("en-US");
  const formattedDec = decPartRaw ? `.${decPartRaw.slice(0, 2).padEnd(2, "0")}` : ".00";
  return `${isNegative ? "-" : ""}PKR ${formattedInt}${formattedDec}`;
}

export function formatSignedPKR(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "PKR -";
  }
  const trimmed = value.trim();
  if (trimmed.startsWith("-") || trimmed.startsWith("+")) {
    return formatPKR(trimmed);
  }
  if (/^0+(\.0+)?$/.test(trimmed)) {
    return formatPKR(trimmed);
  }
  return `+${formatPKR(trimmed)}`;
}

export function formatSignedPct(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "-";
  }
  const trimmed = value.trim();
  if (trimmed.startsWith("-") || trimmed.startsWith("+") || /^0+(\.0+)?$/.test(trimmed)) {
    return `${trimmed}%`;
  }
  return `+${trimmed}%`;
}

export function isNegativeDecimal(value: string | null | undefined): boolean {
  if (!value) {
    return false;
  }
  return value.trim().startsWith("-");
}

export function formatDecimalString(value: string | null | undefined): string {
  if (value === null || value === undefined || value.trim() === "") {
    return "-";
  }
  const trimmed = value.trim();
  const isNegative = trimmed.startsWith("-");
  const unsigned = isNegative ? trimmed.slice(1) : trimmed;
  const [intPart, decPart] = unsigned.split(".");
  if (!intPart || !/^\d+$/.test(intPart)) {
    return trimmed;
  }
  const formattedInt = BigInt(intPart).toLocaleString("en-US");
  return `${isNegative ? "-" : ""}${formattedInt}${decPart ? `.${decPart}` : ""}`;
}

export function formatIsoDateTime(iso: string | null | undefined): string {
  if (!iso) {
    return "-";
  }
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return iso;
  }
  return parsed.toLocaleString("en-PK", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}