// @vitest-environment node
import { describe, expect, it } from "vitest";
import { addDays, applyDates, isIsoDay, presetRange, usesDates } from "./dateFilter";

describe("dashboard date filters", () => {
  const today = new Date(2026, 11, 25);           // 25 Dec 2026, local time

  it("gives a preset as first day and the day after today", () => {
    expect(presetRange("7d", today)).toEqual({ from: "2026-12-19", to: "2026-12-26" });
    expect(presetRange("30d", today)).toEqual({ from: "2026-11-26", to: "2026-12-26" });
    expect(presetRange("nonsense", today)).toEqual(presetRange("30d", today));
  });

  it("fills both placeholders, quoted or not, as date literals", () => {
    const sql = "SELECT 1 WHERE d >= {{date_from}} AND d < '{{ date_to }}'";
    expect(usesDates(sql)).toBe(true);
    expect(applyDates(sql, { from: "2026-12-01", to: "2026-12-08" }))
      .toBe("SELECT 1 WHERE d >= '2026-12-01' AND d < '2026-12-08'");
    expect(usesDates("SELECT 1")).toBe(false);
    expect(applyDates("SELECT 1", { from: "x", to: "y" })).toBe("SELECT 1");
  });

  it("never puts anything but a real day into SQL", () => {
    const sql = "SELECT 1 WHERE d >= {{date_from}}";
    const out = applyDates(sql, { from: "2026-12-01' OR '1'='1", to: "2026-12-08" });
    expect(out).toMatch(/^SELECT 1 WHERE d >= '\d{4}-\d{2}-\d{2}'$/);
    expect(isIsoDay("2026-02-31")).toBe(false);
    expect(isIsoDay("2026-02-28")).toBe(true);
  });

  it("adds days across months and years", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });
});
