const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(projectRoot, 'src/web/templates/index.html'), 'utf8');
const jsIds = new Set();
['app.js', 'ui.js', 'utils.js', 'state.js', 'data.js'].forEach(file => {
    const js = fs.readFileSync(path.join(projectRoot, 'src/web/static/js', file), 'utf8');
    for (const match of js.matchAll(/\$\(\'([a-zA-Z0-9_-]+)\'\)/g)) {
        jsIds.add(match[1]);
    }
});

const strippedHtml = html.replace(/<!--[\s\S]*?-->/g, '');
const validIds = new Set([...strippedHtml.matchAll(/id=\"([a-zA-Z0-9_-]+)\"/g)].map(m => m[1]));

jsIds.forEach(id => {
    if (!validIds.has(id)) {
        console.log('REALLY MISSING (commented out or missing):', id);
    }
});
