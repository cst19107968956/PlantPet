const fs = require('fs');
const path = require('path');

const indexPath = path.join(path.resolve(__dirname, '..'), 'src/web/templates/index.html');
let html = fs.readFileSync(indexPath, 'utf8');
const version = Date.now();
html = html.replace(/src=\"\/static\/js\/([a-zA-Z0-9_.-]+\.js)(?:\?v=\d+)?\"/g, 'src="/static/js/$1?v=' + version + '"');
html = html.replace(/href=\"\/static\/css\/([a-zA-Z0-9_.-]+\.css)(?:\?v=\d+)?\"/g, 'href="/static/css/$1?v=' + version + '"');
fs.writeFileSync(indexPath, html);
console.log('Cache busters added');
