// Sentry browser SDK for the Trivial Things static sites. Built per site by
// build.mjs, which fills in __SENTRY_DSN__ and __APP_NAME__.
import { init, setTag } from '@sentry/browser';

// Only our own sites report errors. The DSN is ours, so copies run by other
// people (or on localhost) must not send anything to it.
const OUR_HOSTS = [
  'trivial-things.onrender.com',
  'trivial-things-ashwga.onrender.com',
  'trivial-things-crossover-size-converter.onrender.com',
  'allseeingowl.github.io',
];

init({
  dsn: __SENTRY_DSN__,
  enabled: OUR_HOSTS.includes(location.hostname),
  environment: 'production',
  // Sentry v11 collects user info (including IP addresses), cookies, headers,
  // query strings and request bodies by default. All of it stays out of Sentry.
  dataCollection: {
    userInfo: false,
    cookies: false,
    httpHeaders: false,
    httpBodies: [],
    urlQueryParams: false,
  },
});
// All Trivial Things apps share one Sentry project; this tags the site.
setTag('app', __APP_NAME__);
