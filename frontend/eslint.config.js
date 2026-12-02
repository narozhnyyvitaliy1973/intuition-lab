import pluginVue from 'eslint-plugin-vue'
import tseslint from 'typescript-eslint'

export default tseslint.config(
  { ignores: ['dist/**', 'node_modules/**'] },
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],
  {
    files: ['**/*.vue'],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
  },
  {
    // The public showcase must never include laboratory code (requirement 1.3).
    files: ['src/showcase/**/*.{ts,vue}', 'src/shared/**/*.{ts,vue}'],
    rules: {
      'no-restricted-imports': [
        'error',
        { patterns: [{ group: ['@/lab/*', '../lab/*', '../../lab/*'], message: 'Showcase and shared code must not import lab modules.' }] },
      ],
    },
  },
  {
    // Playback is a pure function of recorded data: no randomness (requirement 22.1).
    files: ['src/shared/playback/**/*.ts'],
    rules: {
      'no-restricted-properties': [
        'error',
        { object: 'Math', property: 'random', message: 'Playback must not use randomness.' },
        { object: 'crypto', property: 'getRandomValues', message: 'Playback must not use randomness.' },
      ],
    },
  },
)
