import { describe, expect, it } from "vitest";
import { formatStatus } from "./utils";

describe("formatStatus", () => {
  it("reads snake-case API codes as words", () => {
    expect(formatStatus("not_configured")).toBe("Not configured");
    expect(formatStatus("partial_success")).toBe("Partial success");
  });

  it("keeps aliases and values that are already words", () => {
    expect(formatStatus("ok")).toBe("OK");
    expect(formatStatus("stale")).toBe("Overdue");
    expect(formatStatus("connected")).toBe("Connected");
    expect(formatStatus("Let's Encrypt")).toBe("Let's Encrypt");
    expect(formatStatus("my_table_2")).toBe("My_table_2");
    expect(formatStatus(null)).toBe("");
  });
});
