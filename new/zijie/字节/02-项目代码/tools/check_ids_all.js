const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(projectRoot, 'src/web/templates/index.html'), 'utf8');
const htmlIds = new Set([...html.matchAll(/id=\"([a-zA-Z0-9_-]+)\"/g)].map(m => m[1]));
let missing = new Set();
['app.js', 'ui.js', 'utils.js', 'state.js', 'data.js'].forEach(file => {
    const js = fs.readFileSync(path.join(projectRoot, 'src/web/static/js', file), 'utf8');
    const jsIds = [...js.matchAll(/\$\(\'([a-zA-Z0-9_-]+)\'\)/g)].map(m => m[1]);
    jsIds.forEach(id => {
        if(!htmlIds.has(id)) missing.add(id + ' in ' + file);
    });
});
console.log('Missing IDs:', Array.from(missing));
