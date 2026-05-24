const fs = require('fs');
const path = require('path');

const projectRoot = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(projectRoot, 'src/web/templates/index.html'), 'utf8');
const match = html.match(/<span class=\"weather-badge\" id=\"weatherBadge\">([^<]+)<\/span>/);
console.log('weatherBadge html:', match ? match[1] : 'not found');
