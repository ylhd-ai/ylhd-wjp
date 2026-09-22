import { describe, expect, it } from 'vitest'
import { buildDirectoryEntries } from '../utils/inquiry-file-browser'

describe('询案资料目录浏览', () => {
  it('按相对路径只展示当前目录的文件夹和文件', () => {
    const files = [
      { id: 1, original_name: '生产单.xlsx', relative_path: '生产资料/生产单.xlsx' },
      { id: 2, original_name: '外观图.pdf', relative_path: '生产资料/图纸/外观图.pdf' },
      { id: 3, original_name: '说明书.pdf', relative_path: '说明书.pdf' },
    ]

    expect(buildDirectoryEntries(files, '')).toEqual({
      folders: [{ type: 'folder', name: '生产资料', path: '生产资料' }],
      files: [{ type: 'file', file: files[2] }],
    })
    expect(buildDirectoryEntries(files, '生产资料')).toEqual({
      folders: [{ type: 'folder', name: '图纸', path: '生产资料/图纸' }],
      files: [{ type: 'file', file: files[0] }],
    })
  })
})
