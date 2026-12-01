import {
  formatDecimalString,
  formatPKR,
  formatSignedPct,
  formatSignedPKR,
  isNegativeDecimal,
} from "./formatters";

describe("formatters", () => {
  it("formats positive and negative PKR decimal strings without float drift", () => {
    expect(formatPKR("125000.50")).toBe("PKR 125,000.50");
    expect(formatPKR("999999999999.99")).toBe("PKR 999,999,999,999.99");
    expect(formatPKR("-4500.5")).toBe("-PKR 4,500.50");
    expect(formatPKR(null)).toBe("PKR -");
  });

  it("formats signed PKR and signed percentages accurately", () => {
    expect(formatSignedPKR("15200.00")).toBe("+PKR 15,200.00");
    expect(formatSignedPKR("-3200.75")).toBe("-PKR 3,200.75");
    expect(formatSignedPKR("0.00")).toBe("PKR 0.00");

    expect(formatSignedPct("12.45")).toBe("+12.45%");
    expect(formatSignedPct("-4.10")).toBe("-4.10%");
    expect(formatSignedPct("0.00")).toBe("0.00%");
    expect(formatSignedPct(null)).toBe("-");
  });

  it("detects negative decimals and formats raw quantity decimals", () => {
    expect(isNegativeDecimal("-0.01")).toBe(true);
    expect(isNegativeDecimal("0.01")).toBe(false);
    expect(formatDecimalString("1234.567")).toBe("1,234.567");
  });
});