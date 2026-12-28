import js from '@eslint/js';
import globals from 'globals';

export default [
    js.configs.recommended,
    {
        files: ['to_do_list/Static/js/*.{js,mjs}'],
        languageOptions: {
            globals: {
                ...globals.browser,
                Todo: 'readonly',
                Swal: 'readonly',
                particlesJS: 'readonly'
            }
        }
    },
    {
        files: ['to_do_list/Static/js/*.js'],
        languageOptions: { sourceType: 'script' }
    }
];
