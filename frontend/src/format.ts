import { type Claim } from "./api";

export const money = (value: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(value);

export const date = (value: string) =>
  new Date(value).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

export const localDateTime = (value?: string | null) => {
  if (!value) return "";
  const parsed = new Date(value);
  return new Date(parsed.getTime() - parsed.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
};

export const claimState = (claim: Claim) =>
  claim.superseded_by
    ? "superseded"
    : claim.stale
      ? "stale"
      : claim.expires_at && new Date(claim.expires_at).getTime() <= Date.now()
        ? "expired"
        : claim.verification;
