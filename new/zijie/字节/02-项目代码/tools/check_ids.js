const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const appJs = fs.readFileSync(path.join(projectRoot, 'src/web/static/js/app.js'), 'utf8');
const indexHtml = fs.readFileSync(path.join(projectRoot, 'src/web/templates/index.html'), 'utf8');

const idMatchesInJs = [...appJs.matchAll(/\$\(\'([a-zA-Z0-9_-]+)\'\)/g)];
const idsInJs = idMatchesInJs.map(m => m[1]);

const idMatchesInHtml = [...indexHtml.matchAll(/id=\"([a-zA-Z0-9_-]+)\"/g)];
const idsInHtml = idMatchesInHtml.map(m => m[1]);

const missingIds = idsInJs.filter(id => !idsInHtml.includes(id));
console.log('Missing IDs in HTML that JS tries to select:', [...new Set(missingIds)]);
