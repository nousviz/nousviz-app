import { describe, expect, it } from "vitest";
import { apiErrorMessage } from "./apiError";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("apiErrorMessage", () => {
  it("uses the API's detail string", async () => {
    expect(await apiErrorMessage(json(409, { detail: "Connection is in use" }))).toBe("Connection is in use");
  });
  it("joins FastAPI validation errors", async () => {
    const res = json(422, { detail: [{ msg: "field required" }, { msg: "too long" }] });
    expect(await apiErrorMessage(res)).toBe("field required; too long");
  });
  it("falls back to the status when the body isn't JSON or has no detail", async () => {
    expect(await apiErrorMessage(new Response("Bad gateway", { status: 502 }))).toBe("The server answered 502.");
    expect(await apiErrorMessage(json(500, { error: "x" }))).toBe("The server answered 500.");
  });
  it("leaves the response body readable for the caller", async () => {
    const res = json(400, { detail: "nope" });
    await apiErrorMessage(res);
    expect(await res.json()).toEqual({ detail: "nope" });
  });
});
