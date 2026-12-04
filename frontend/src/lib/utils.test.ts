import { describe, expect, it } from "vitest";
import { assetLabel, formatCompactINR, formatINR, formatPct, initials, pnlClass, timeAgo } from "./utils";

describe("formatINR", () => {
  it("formats whole rupees with Indian grouping", () => {
    expect(formatINR(1234567)).toBe("₹12,34,567");
  });
  it("formats decimals when asked", () => {
    expect(formatINR(1234.5, { decimals: true })).toBe("₹1,234.50");
  });
  it("adds a plus sign for positive values when requested", () => {
    expect(formatINR(500, { sign: true })).toBe("+₹500");
    expect(formatINR(-500, { sign: true })).toBe("-₹500");
  });
  it("returns a dash for null", () => {
    expect(formatINR(null)).toBe("—");
  });
});

describe("formatCompactINR", () => {
  it("uses lakh and crore", () => {
    expect(formatCompactINR(1_50_000)).toBe("₹1.50 L");
    expect(formatCompactINR(2_50_00_000)).toBe("₹2.50 Cr");
    expect(formatCompactINR(-75_000)).toBe("-₹75,000");
  });
});

describe("formatPct", () => {
  it("signs positive numbers and keeps two decimals", () => {
    expect(formatPct(3.456)).toBe("+3.46%");
    expect(formatPct(-1)).toBe("-1.00%");
    expect(formatPct(2, { sign: false, digits: 0 })).toBe("2%");
  });
});

describe("helpers", () => {
  it("maps pnl to colour classes", () => {
    expect(pnlClass(1)).toBe("text-gain");
    expect(pnlClass(-1)).toBe("text-loss");
    expect(pnlClass(0)).toBe("text-muted-foreground");
  });
  it("labels asset classes", () => {
    expect(assetLabel("mutual_fund")).toBe("Mutual Funds");
    expect(assetLabel("something_new")).toBe("Something New");
  });
  it("derives initials", () => {
    expect(initials("Demo Investor")).toBe("DI");
    expect(initials("")).toBe("U");
  });
  it("describes recent times", () => {
    expect(timeAgo(new Date(Date.now() - 30_000).toISOString())).toBe("just now");
    expect(timeAgo(new Date(Date.now() - 5 * 60_000).toISOString())).toBe("5m ago");
  });
});
