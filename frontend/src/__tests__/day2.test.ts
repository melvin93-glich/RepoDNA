import { describe, expect, it } from 'vitest';
import { ApiClientError } from '../api/client';
import { GLOSSARY, getComplexityBand } from '../constants/glossary';
import { computeDagreLayout } from '../graph/layout';
import { buildFileTree } from '../utils/fileTree';

describe('computeDagreLayout', () => {
  it('handles empty graph', () => {
    expect(computeDagreLayout([], [])).toEqual({});
  });

  it('produces deterministic positions and handles cycles', () => {
    const nodes = [{ id: 'a.py' }, { id: 'b.py' }];
    const edges = [
      { source: 'a.py', target: 'b.py' },
      { source: 'b.py', target: 'a.py' },
    ];
    const p1 = computeDagreLayout(nodes, edges);
    const p2 = computeDagreLayout(nodes, edges);
    expect(p1).toEqual(p2);
    expect(typeof p1['a.py'].x).toBe('number');
    expect(typeof p1['b.py'].y).toBe('number');
  });
});

describe('buildFileTree', () => {
  it('builds a sorted directory tree from POSIX paths', () => {
    const tree = buildFileTree([
      { path: 'src/b.ts' },
      { path: 'src/a.ts' },
      { path: 'README.md' },
    ]);
    expect(tree[0].name).toBe('src');
    expect(tree[0].isDir).toBe(true);
    expect(tree[0].children.map((c) => c.name)).toEqual(['a.ts', 'b.ts']);
    expect(tree[1].name).toBe('README.md');
  });
});

describe('glossary and complexity bands', () => {
  it('has non-empty plain-language entries for all expected keys', () => {
    const keys = [
      'cyclomatic_complexity',
      'nesting_depth',
      'branch_count',
      'function_length',
      'dependency',
      'dependent',
      'internal_vs_external',
      'degree_centrality',
      'pagerank',
      'circular_dependency',
      'parse_status',
      'resolution_heuristic',
    ] as const;
    for (const k of keys) {
      expect(GLOSSARY[k].length).toBeGreaterThan(10);
    }
  });

  it('maps complexity bands consistently', () => {
    expect(getComplexityBand(1)).toBe('low');
    expect(getComplexityBand(10)).toBe('low');
    expect(getComplexityBand(11)).toBe('moderate');
    expect(getComplexityBand(20)).toBe('moderate');
    expect(getComplexityBand(21)).toBe('high');
  });
});

describe('ApiClientError', () => {
  it('stores code and message', () => {
    const err = new ApiClientError('INVALID_URL', 'Bad URL');
    expect(err.code).toBe('INVALID_URL');
    expect(err.message).toBe('Bad URL');
  });
});
