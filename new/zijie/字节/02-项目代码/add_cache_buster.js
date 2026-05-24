const fs = require('fs');
let html = fs.readFileSync('src/web/templates/index.html', 'utf8');
const version = Date.now();
html = html.replace(/src=\"\/static\/js\/([a-zA-Z0-9_.-]+\.js)(?:\?v=\d+)?\"/g, 'src="/static/js/$1?v=' + version + '"');
html = html.replace(/href=\"\/static\/css\/([a-zA-Z0-9_.-]+\.css)(?:\?v=\d+)?\"/g, 'href="/static/css/$1?v=' + version + '"');
fs.writeFileSync('src/web/templates/index.html', html);
console.log('Cache busters added');
