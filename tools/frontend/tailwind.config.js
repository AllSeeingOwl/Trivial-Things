// One Tailwind config for every app whose CSS build.sh prebuilds into <app>/static/css/tailwind.css
// (they used to generate it in the browser from a CDN). build.sh sets TAILWIND_APP to the app's folder.
const path = require('path');

const app = process.env.TAILWIND_APP;
if (!app) throw new Error('Set TAILWIND_APP to the app folder (build.sh does this).');
const dir = path.resolve(__dirname, '../..', app);

// Files to scan for class names besides the templates. Whovian Degrees writes its UI in src/*.jsx;
// its static/js/app.js is compiled from those, so it is not scanned.
const SCRIPTS = {
  whovian_degrees: 'src/**/*.jsx',
};

module.exports = {
  content: [dir + '/templates/**/*.html', dir + '/' + (SCRIPTS[app] || 'static/js/**/*.js')],
};
