import { describe, expect, it } from "vitest";
import { formatAxisLabel } from "./chartStyle";

const NOW = new Date("2026-12-22T12:00:00Z");

describe("formatAxisLabel", () => {
  it("shows midnight timestamps and bare dates as the calendar day", () => {
    expect(formatAxisLabel("2026-12-07T00:00:00+00:00", NOW)).toBe("Dec 7");
    expect(formatAxisLabel("2026-12-07T00:00:00Z", NOW)).toBe("Dec 7");
    expect(formatAxisLabel("2026-12-07", NOW)).toBe("Dec 7");
    expect(formatAxisLabel("2026-12-07 00:00:00", NOW)).toBe("Dec 7");
  });

  it("adds the year when it isn't this year", () => {
    expect(formatAxisLabel("2025-03-01", NOW)).toBe("Mar 1, 2025");
  });

  it("keeps a real time of day", () => {
    expect(formatAxisLabel("2026-12-07T14:30:00Z", NOW)).toMatch(/^Dec \d+, \d{1,2}:\d{2}\s?[AP]M$/);
  });

  it("leaves other values alone", () => {
    expect(formatAxisLabel("Sales Pipeline / Closed Lost", NOW)).toBe("Sales Pipeline / Closed Lost");
    expect(formatAxisLabel("subscriber", NOW)).toBe("subscriber");
    expect(formatAxisLabel(42, NOW)).toBe("42");
    expect(formatAxisLabel("2026-13", NOW)).toBe("2026-13");
  });
});
