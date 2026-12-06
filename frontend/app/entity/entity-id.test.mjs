import assert from "node:assert/strict";
import test from "node:test";
import { entityApiPath } from "./entity-id.ts";

test("raw and URL-encoded asset routes request the same API resource", () => {
  const expected = "/api/entity/kgr%3ABSET2024_FIGURE_1.6";
  assert.equal(entityApiPath("kgr:BSET2024_FIGURE_1.6"), expected);
  assert.equal(entityApiPath("kgr%3ABSET2024_FIGURE_1.6"), expected);
});

test("local IDs, prefixed entities and full project URIs survive navigation", () => {
  assert.equal(entityApiPath("China"), "/api/entity/China");
  assert.equal(entityApiPath("ent%3AChina"), "/api/entity/ent%3AChina");
  assert.equal(entityApiPath("http%3A%2F%2Fexample.org%2Fkgmm%2Fentity%2FChina"),
    "/api/entity/http%3A%2F%2Fexample.org%2Fkgmm%2Fentity%2FChina");
});

test("malformed percent escapes reach API validation without crashing the page", () => {
  assert.equal(entityApiPath("kgr%ZZ"), "/api/entity/kgr%25ZZ");
});
