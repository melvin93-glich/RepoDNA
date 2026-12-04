export interface TreeNode<T> {
  name: string;
  path: string;
  isDir: boolean;
  children: TreeNode<T>[];
  file?: T;
}

export function buildFileTree<T extends { path: string }>(files: T[]): TreeNode<T>[] {
  const root: TreeNode<T> = {
    name: '',
    path: '',
    isDir: true,
    children: [],
  };

  for (const file of files) {
    const parts = file.path.split('/').filter(Boolean);
    let current = root;
    let accPath = '';

    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      accPath = accPath ? `${accPath}/${part}` : part;
      const isLast = i === parts.length - 1;

      let child = current.children.find((c) => c.name === part && c.isDir === !isLast);
      if (!child) {
        child = {
          name: part,
          path: accPath,
          isDir: !isLast,
          children: [],
          file: isLast ? file : undefined,
        };
        current.children.push(child);
      }
      current = child;
    }
  }

  const sortNodes = (nodes: TreeNode<T>[]) => {
    nodes.sort((a, b) => {
      if (a.isDir !== b.isDir) return a.isDir ? -1 : 1;
      return a.name.localeCompare(b.name);
    });
    for (const n of nodes) {
      if (n.isDir) sortNodes(n.children);
    }
  };

  sortNodes(root.children);
  return root.children;
}
