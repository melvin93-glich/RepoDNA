export const COMPLEXITY_BANDS = {
  lowMax: 10,
  moderateMax: 20,
} as const;

export function getComplexityBand(complexity: number): 'low' | 'moderate' | 'high' {
  if (complexity <= COMPLEXITY_BANDS.lowMax) return 'low';
  if (complexity <= COMPLEXITY_BANDS.moderateMax) return 'moderate';
  return 'high';
}

export const GLOSSARY = {
  cyclomatic_complexity:
    'A count of independent paths through a function: 1 plus each if, loop, case, catch, ternary and and/or. Higher means more paths to test and understand. Common rule of thumb: 1–10 low, 11–20 moderate, 21+ high. It is a hint, not a verdict.',
  nesting_depth:
    'How many control blocks (if, loops, try, switch) are stacked inside each other. Deep nesting is harder to read.',
  branch_count:
    'Number of decision branches (if/else-if, switch cases, ternaries) in a function.',
  function_length:
    "Lines from the function's first line to its last, including blanks and comments.",
  dependency:
    'A file that this file imports. If A imports B, B is a dependency of A.',
  dependent:
    'A file that imports this file. If A imports B, A is a dependent of B. Many dependents means a change here may affect many files.',
  internal_vs_external:
    'Internal imports point to files inside this repository. External imports are libraries (standard library or third-party) and are not shown as graph nodes.',
  degree_centrality:
    'How connected a file is: (imports + importers) ÷ (number of files − 1). Higher means more directly connected to other files.',
  pagerank:
    'A score for how foundational a file is: files imported by many important files score higher. Scores are relative and sum to 1 across the graph.',
  circular_dependency:
    'Files that import each other directly or through a chain. They can make code harder to change and test.',
  parse_status:
    "Whether RepoDNA could read the file's structure. 'Partial' means the file had syntax errors, so results may be incomplete.",
  resolution_heuristic:
    'RepoDNA resolves imports using file paths and common config. Unusual aliases or generated imports may appear as external or unresolved.',
  base_target_commit:
    'Base is the starting commit; Target is the newer (or compared) commit. RepoDNA diffs Base -> Target.',
  direct_impact:
    'Files that directly import at least one changed source file (distance 1 in the dependency graph).',
  indirect_impact:
    'Files that import a directly affected file through a chain of imports (distance >= 2). Potential impact, not confirmed breakage.',
  risk_score:
    'A 0–100 heuristic estimate combining change size, affected dependents, touched function complexity, PageRank importance, and test linkage.',
  risk_factor:
    'One measurable input to the risk score, normalized to 0–1 and weighted.',
  data_completeness:
    'Fraction of total risk weight (100) whose underlying signals were available for this comparison.',
  touched_function:
    'A function whose line range overlaps at least one changed diff hunk in the target commit.',
  test_linkage:
    'Whether detected test files directly import a changed source file in the dependency graph. Does not measure runtime coverage.',
  heuristic:
    'A rule-of-thumb estimate from static signals; it is not a confirmed bug prediction or test execution result.',
} as const;

export type GlossaryKey = keyof typeof GLOSSARY;
