export const CATEGORIES = ["Manufacturing", "Quality", "Automation", "Energy", "Maintenance", "Data"] as const;
export type Category = (typeof CATEGORIES)[number];
export const INDUSTRIES = ["Automotive", "Food processing", "Metals", "Textiles", "Pharmaceuticals", "Water", "Logistics"] as const;
export const DIFFICULTIES = ["beginner", "intermediate", "advanced"] as const;
export const STATUS_LABEL = { draft: "Draft", published: "Open", paused: "Paused", in_review: "In review", resolved: "Resolved", archived: "Closed" } as const;

export type Challenge = {
  id: string;
  slug: string;
  title: string;
  organization: { id: string; name: string; verification_status: string };
  industry: (typeof INDUSTRIES)[number];
  category: Category;
  difficulty: (typeof DIFFICULTIES)[number];
  skills: string[];
  status: keyof typeof STATUS_LABEL;
  problem_statement: string;
  context: string;
  constraints: string;
  expected_outcome: string;
  saved: boolean;
};

export const SECTIONS = [
  ["problem_statement", "Problem"],
  ["context", "Context"],
  ["constraints", "Constraints"],
  ["expected_outcome", "Expected outcome"],
] as const;

const STOP = new Set("a an and any are as at be been by can did do does for from has have how i if in is it its long many may much must need of on or our should so some than that the their them there they this to was we were what when where which who why will with would you your".split(" "));

export function words(text: string): string[] {
  return (text.toLowerCase().match(/[a-z0-9]+/g) ?? [])
    .filter((w) => w.length > 1 && !STOP.has(w))
    .map((w) => (w.length > 4 ? w.replace(/(ing|ed|es|s)$/, "") : w));
}

const overlap = (query: string[], text: string) => {
  const have = new Set(words(text));
  return new Set(query.filter((w) => have.has(w))).size;
};

export type Citation = { source: string; quote: string };
export type Answer = { answer: string | null; citations: Citation[] };

/** Matching sentences by keyword, for visitors and for when the assistant is unavailable. */
export function askBrief(c: Challenge, question: string): Citation[] {
  const query = words(question);
  return SECTIONS.flatMap(([key, source]) =>
    c[key].split(/(?<=[.!?])\s+/).map((quote) => {
      const inText = overlap(query, quote);
      // Naming a section ("what are the constraints?") counts as asking for it.
      return { source, quote, score: inText + (overlap(query, source) ? 1.5 : 0) };
    }))
    .filter((s) => s.score >= Math.min(1.5, new Set(query).size) && s.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 3)
    .map(({ source, quote }) => ({ source, quote }));
}

export const sharedSkills = (c: Challenge, skills: string[]) =>
  c.skills.filter((s) => skills.some((m) => m.toLowerCase() === s.toLowerCase()));
