#!/usr/bin/env node
// Markdown language server for JupyterLab (jupyterlab-lsp): remark-language-server's
// setup, plus remark-lint's recommended rules so students get warnings without
// writing a config file. A .remarkrc in their folder still adds to or changes them.
// final-newline is off: notebook cells never end with a newline.
import {remark} from 'remark'
import remarkLintFinalNewline from 'remark-lint-final-newline'
import remarkPresetLintRecommended from 'remark-preset-lint-recommended'
import {createUnifiedLanguageServer} from 'unified-language-server'

process.title = 'jss-markdown-language-server'

createUnifiedLanguageServer({
  configurationSection: 'remark',
  defaultProcessor: remark,
  ignoreName: '.remarkignore',
  packageField: 'remarkConfig',
  pluginPrefix: 'remark',
  plugins: [...remarkPresetLintRecommended.plugins, [remarkLintFinalNewline, false]],
  processorName: 'remark',
  processorSpecifier: 'remark',
  rcName: '.remarkrc'
})
