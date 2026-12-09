import { describe, expect, it } from "vitest";
import { needsFirstAdmin } from "./auth-state";

describe("needsFirstAdmin", () => {
  it("asks for the first admin when no account exists, with auth on", () => {
    expect(needsFirstAdmin({ auth_required: true, users_exist: false })).toBe(true);
  });

  it("asks for the first admin when no account exists, even with auth off", () => {
    // The setup wizard can finish without creating the admin, leaving
    // AUTH_REQUIRED=false and no users. The dashboard would only return 403s.
    expect(needsFirstAdmin({ auth_required: false, users_exist: false })).toBe(true);
  });

  it("does not ask once an account exists", () => {
    expect(needsFirstAdmin({ auth_required: true, users_exist: true })).toBe(false);
    expect(needsFirstAdmin({ auth_required: false, users_exist: true })).toBe(false);
  });
});
