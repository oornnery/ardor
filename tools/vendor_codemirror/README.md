# CodeMirror 6 bundle

Builds `src/ardor/libs/codemirror/codemirror.js`: CodeMirror 6, its languages and the Vim keys in one IIFE file (`window.ArdorCM`).
`entry.js` picks what goes in; `package.json` and `package-lock.json` pin the versions.

```bash
cd tools/vendor_codemirror
npm ci --ignore-scripts
npx vite build
cp dist/codemirror.js ../../src/ardor/libs/codemirror/
sha256sum dist/codemirror.js   # write it in src/ardor/libs/codemirror/SOURCE.txt
rm -r node_modules dist
```

To bump a version: change `package.json`, `npm install --ignore-scripts`, rebuild, update SOURCE.txt.
