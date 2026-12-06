/**
 * @fileoverview ESLint rules from the Google JavaScript Style Guide
 * (https://google.github.io/styleguide/jsguide.html). Layout is left to
 * clang-format --style=Google.
 */

import js from '@eslint/js';
import jsdoc from 'eslint-plugin-jsdoc';
import globals from 'globals';

const google = {
  'curly': ['error', 'multi-line'],
  'eqeqeq': ['error', 'always', {null: 'ignore'}],
  'guard-for-in': 'error',
  'new-cap': 'error',
  'no-array-constructor': 'error',
  'no-new-wrappers': 'error',
  'no-throw-literal': 'error',
  'no-var': 'error',
  'one-var': ['error', {var : 'never', let : 'never', const : 'never'}],
  'prefer-const': ['error', {destructuring: 'all'}],
  'prefer-rest-params': 'error',
  'prefer-spread': 'error',
  'no-unused-vars': ['error', {args: 'none', caughtErrors: 'none'}],
  'quotes': ['error', 'single', {allowTemplateLiterals: true}],
  'jsdoc/require-jsdoc': [
    'error', {
      require: {FunctionDeclaration: true, ClassDeclaration: true},
    }
  ],
  'jsdoc/check-param-names': 'error',
  'jsdoc/require-param-type': 'error',
  'jsdoc/require-returns-type': 'error',
};

export default [
  {ignores: ['**/node_modules/', '.venv/', 'data/']},
  js.configs.recommended,
  {
    plugins: {jsdoc},
    settings: {jsdoc: {mode: 'closure'}},
    rules: google,
  },
  {
    files: ['corebot/static/**/*.js'],
    languageOptions: {sourceType: 'module', globals: globals.browser},
  },
  {
    files: ['desktop/main.js', 'desktop/preload.js', 'desktop/bounds.js'],
    languageOptions: {sourceType: 'commonjs', globals: globals.node},
  },
  {
    files: ['corebot/static/theme.js'],
    languageOptions: {sourceType: 'script'},
  },
  {
    files: ['desktop/offline.js'],
    languageOptions: {sourceType: 'script', globals: globals.browser},
  },
  {
    files: ['tests/js/**/*.js', 'eslint.config.js'],
    languageOptions: {sourceType: 'module', globals: globals.node},
  },
];
