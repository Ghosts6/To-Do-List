# Frontend dependencies

The Django static directory contains the following browser dependencies. They are served locally by WhiteNoise. No JavaScript package manager is needed to run the app.

| Package | Version | Files under `to_do_list/to_do_list/Static/vendor/` |
| --- | --- | --- |
| `@fortawesome/fontawesome-free` | 6.7.2 | `fontawesome/` contains the solid and brand WOFF2 fonts, the combined Font Awesome, solid and brand minified stylesheets with unused TTF fallbacks omitted, and the license. |
| `@fontsource/poppins` | 5.3.1 | `poppins/` contains the Latin WOFF2 files at 500, 600 and 700 and the OFL license. |
| `@fontsource/encode-sans-semi-condensed` | 5.3.1 | `encode-sans/` contains the Latin WOFF2 file at 200 and the OFL license. |
| `particles.js` | 2.0.0 | `particles/` contains the MIT license and the published `particles.js` minified with esbuild 0.25.12. |
| `sweetalert2` | 11.26.28 | `sweetalert2/` contains the published minified JS and CSS from `dist/` and the MIT license. |
| `three` | 0.180.0 | `three/` contains the MIT license and a tree-shaken ES module for the 3D checklist. |

To reproduce the Three.js bundle, run these commands in a temporary directory. Copy `three.min.mjs` and `node_modules/three/LICENSE` (as `LICENSE.txt`) to `Static/vendor/three/`.

```sh
npm install --ignore-scripts --no-fund --no-audit three@0.180.0 esbuild@0.25.12
cat > three-exports.mjs <<'EOF'
export {
    DirectionalLight, ExtrudeGeometry, Group, HemisphereLight, Mesh, MeshStandardMaterial,
    OrthographicCamera, Path, Scene, Shape, WebGLRenderer
} from 'three';
EOF
./node_modules/.bin/esbuild three-exports.mjs --minify --bundle --format=esm --target=es2020 --outfile=three.min.mjs
perl -pi -e 's/[ \t]+$//' three.min.mjs
```
