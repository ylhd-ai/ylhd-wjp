function normalizePath(path) {
  return String(path || '')
    .replaceAll('\\', '/')
    .split('/')
    .filter(Boolean)
    .join('/')
}

export function buildDirectoryEntries(files, currentPath = '') {
  const directory = normalizePath(currentPath)
  const prefix = directory ? `${directory}/` : ''
  const folders = new Map()
  const visibleFiles = []

  for (const file of files || []) {
    const relativePath = normalizePath(file.relative_path || file.original_name)
    if (!relativePath.startsWith(prefix)) continue

    const rest = relativePath.slice(prefix.length)
    if (!rest) continue

    const [first, ...remaining] = rest.split('/')
    if (remaining.length) {
      const folderPath = `${prefix}${first}`
      folders.set(folderPath, { type: 'folder', name: first, path: folderPath })
    } else {
      visibleFiles.push({ type: 'file', file })
    }
  }

  return {
    folders: [...folders.values()].sort((left, right) => left.name.localeCompare(right.name, 'zh-CN')),
    files: visibleFiles.sort((left, right) => {
      const leftName = left.file.original_name || left.file.relative_path || ''
      const rightName = right.file.original_name || right.file.relative_path || ''
      return leftName.localeCompare(rightName, 'zh-CN')
    }),
  }
}
