import { CATEGORIES, DIFFICULTIES, INDUSTRIES, STATUS_LABEL } from "@/lib/challenges";

export const FILTERS: [string, string, [string, string][]][] = [
  ["category", "Category", CATEGORIES.map((c) => [c, c])],
  ["industry", "Industry", INDUSTRIES.map((c) => [c, c])],
  ["difficulty", "Difficulty", DIFFICULTIES.map((c) => [c, c[0].toUpperCase() + c.slice(1)])],
  ["status", "Status", (["published", "in_review", "resolved"] as const).map((c) => [c, STATUS_LABEL[c]])],
];
