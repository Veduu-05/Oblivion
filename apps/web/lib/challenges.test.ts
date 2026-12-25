import assert from "node:assert/strict";
import { test } from "node:test";
import { safeNext } from "./api.ts";
import { askBrief, type Challenge } from "./challenges.ts";

const bearing = {
  problem_statement: "Spindle bearings fail without warning.",
  context: "Twelve lathes run two shifts. We have eight months of recordings.",
  constraints: "Sensors must be fitted without opening the housing. Hardware should cost less than one bearing.",
  expected_outcome: "A method that flags a failing bearing ten days ahead.",
} as Challenge;

test("assistant quotes the brief word for word, or returns nothing", () => {
  const cites = askBrief(bearing, "What are the constraints?");
  assert.equal(cites.length, 2);
  assert.ok(cites.every((c) => c.source === "Constraints" && bearing.constraints.includes(c.quote)));
  assert.deepEqual(askBrief(bearing, "Who won the cricket world cup?"), []);
  assert.deepEqual(askBrief(bearing, ""), []);
});

test("sign-in only returns to pages on this site", () => {
  assert.equal(safeNext("/challenges/hot-loud-1a2b3c"), "/challenges/hot-loud-1a2b3c");
  for (const bad of [null, "", "//evil.example", "https://evil.example", "/challenges/../x", "/\\evil"]) assert.equal(safeNext(bad), "/dashboard");
});
