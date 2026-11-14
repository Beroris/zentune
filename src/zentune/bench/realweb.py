"""The "realweb" scenario: live websites, for measuring what a content blocker such as uBlock
Origin saves or costs. It needs an internet connection and is opt-in (`--scenarios ...,realweb`),
because live pages change from run to run.

Two sets of sites (`--sites`):
* ``news``: ad-heavy news front pages, where a content blocker has the most to do.
* ``everyday``: sites people keep open that have few or no ads (AI chat sites, Google search,
  Wikipedia, a page on localhost) plus YouTube, to see whether a content blocker costs more
  than it saves there, and whether trusting those sites in it (switching it off for them) helps.

Every session starts from the same template profile. The template has visited each site once
and accepted its cookie banner, so sessions see the sites as a returning visitor would, with
ads loaded, rather than as a first-time visitor stuck behind a consent dialog.
"""

from __future__ import annotations

import time

REALWEB_VERSION = "1"

# Ad-heavy sites that load without signing in. Chosen for having many ads and trackers, not
# as a judgement of the sites. Changing a list makes results incomparable with older runs,
# so bump its version in SITE_SETS when you do.
REAL_SITES = [
    "https://www.dailymail.co.uk/home/index.html",
    "https://www.mirror.co.uk/",
    "https://www.express.co.uk/",
    "https://www.independent.co.uk/",
    "https://www.thesun.co.uk/",
    "https://edition.cnn.com/",
    "https://www.forbes.com/",
    "https://weather.com/",
]

# All signed out. "local:" pages are served by the benchmark's own workload server at
# http://localhost:<port>, standing in for a web app you develop or self-host. The first site is
# the one scrolled; the last one opened is the tab in front.
# Left out because they don't serve automated browsers: Google search results (a "/sorry"
# robot check) and claude.ai (a Cloudflare challenge page).
EVERYDAY_SITES = [
    "https://en.wikipedia.org/wiki/Web_browser",
    "https://www.google.com/",
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://www.perplexity.ai/",
    "https://copilot.microsoft.com/",
    "local:/app/1",
    "https://chatgpt.com/",
]

SITE_SETS = {"news": ("1", REAL_SITES), "everyday": ("1", EVERYDAY_SITES)}

# What a content blocker is told to trust (switch off for) in the "trust" configurations:
# the hosts of the set's sites. uBlock Origin matches a trusted host and its subdomains.
UBLOCK_ORIGIN = "uBlock0@raymondhill.net"


def site_urls(name: str, server) -> list[str]:
    """The set's URLs, with local: pages pointed at the workload server on localhost."""
    return [f"http://localhost:{server.port}{u[len('local:'):]}" if u.startswith("local:") else u
            for u in SITE_SETS[name][1]]


def trusted_hosts(urls: list[str]) -> list[str]:
    from urllib.parse import urlsplit
    hosts = []
    for u in urls:
        h = urlsplit(u).hostname or ""
        h = h[4:] if h.startswith("www.") else h
        if h and h not in hosts:
            hosts.append(h)
    return hosts


# Run in uBlock Origin's own trusted-sites page (whitelist.html): replace the list the way its
# "Apply changes" button does, then read it back.
UBO_SET_TRUSTED_JS = """
const [text] = arguments; const done = arguments[arguments.length - 1];
const w = window.wrappedJSObject || window;
const deadline = Date.now() + 20000;
(function go() {
  if (!(w.vAPI && w.vAPI.messaging)) {
    if (Date.now() > deadline) return done({error: "uBlock Origin's page did not load"});
    return setTimeout(go, 100);
  }
  const msg = new w.Object(); msg.what = "setWhitelist"; msg.whitelist = text;
  w.vAPI.messaging.send("dashboard", msg).then(() => {
    const q = new w.Object(); q.what = "getWhitelist";
    return w.vAPI.messaging.send("dashboard", q);
  }).then(r => done({whitelist: Array.from(r.whitelist)}), e => done({error: String(e)}));
})();
"""

# Map each site to its "site" (scheme-less registrable domain), as Fission groups processes.
SITES_OF_JS = """
return arguments[0].map(u => {
  const h = Services.io.newURI(u).host;
  try { return Services.eTLD.getBaseDomainFromHost(h); } catch (e) { return h; }
});
"""

# Click the "accept" button of a cookie banner, if this document (or an open shadow root in
# it) has one. Matches the usual wording of the common consent platforms.
ACCEPT_CONSENT_JS = r"""
const re = /^\s*(accept|accept all|accept all cookies|accept cookies|accept & continue|accept and continue|agree|i agree|agree & close|agree and close|agree to all|agree & proceed|i accept|allow all|allow all cookies|allow cookies|yes,? i['’]m happy|got it|continue with recommended cookies)\s*$/i;
function find(root, depth) {
  for (const el of root.querySelectorAll('button, a[role="button"], [role="button"], input[type="button"], input[type="submit"]')) {
    const t = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
    if (re.test(t) && el.getClientRects().length) return el;
  }
  if (depth < 4) for (const el of root.querySelectorAll('*')) if (el.shadowRoot) {
    const f = find(el.shadowRoot, depth + 1); if (f) return f;
  }
  return null;
}
const el = find(document, 0);
if (!el) return null;
const label = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
el.click();
return label;
"""

# Count every HTTP request the browser completes, and the bytes it received, from the parent
# process. A request a content blocker cancels never completes, so it isn't counted.
NET_START_JS = """
if (window.__ztNet) Services.obs.removeObserver(window.__ztNet.obs, "http-on-stop-request");
const net = {requests: 0, bytes: 0, byTab: new Map(), bySource: new Map(), otherHosts: new Map()};
net.obs = {observe(subject) {
  try {
    const ch = subject.QueryInterface(Ci.nsIHttpChannel);
    const bytes = Math.max(ch.transferSize || 0, 0);
    net.requests++;
    net.bytes += bytes;
    // Which tab asked for it: the tab whose page (or a frame in it) made the request.
    // Requests from the browser itself or an extension belong to no tab.
    let key = "";
    try {
      const bc = BrowsingContext.get(ch.loadInfo.browsingContextID);
      const tab = bc && bc.top.embedderElement && gBrowser.getTabForBrowser(bc.top.embedderElement);
      if (tab) key = tab.linkedPanel;
    } catch (e) {}
    if (!key) {
      // No tab: a service worker, an extension or the browser itself. Record whose it is (the
      // site of a service worker) and where it went.
      let src = "unknown";
      try {
        const p = ch.loadInfo.loadingPrincipal || ch.loadInfo.triggeringPrincipal;
        if (p.isSystemPrincipal) src = "browser";
        else if (p.addonId) src = "extension:" + p.addonId;
        else if (p.isContentPrincipal) { try { src = p.baseDomain || p.host; } catch (e) { src = p.host; } }
      } catch (e) {}
      const s = net.bySource.get(src) || {requests: 0, bytes: 0};
      s.requests++; s.bytes += bytes;
      net.bySource.set(src, s);
      let host = "?";
      try { host = ch.URI.host; } catch (e) {}
      net.otherHosts.set(host, (net.otherHosts.get(host) || 0) + 1);
    }
    const r = net.byTab.get(key) || {requests: 0, bytes: 0};
    r.requests++; r.bytes += bytes;
    net.byTab.set(key, r);
  } catch (e) {}
}};
Services.obs.addObserver(net.obs, "http-on-stop-request");
window.__ztNet = net;
return true;
"""

NET_STOP_JS = """
const net = window.__ztNet;
if (!net) return {requests: 0, bytes: 0};
Services.obs.removeObserver(net.obs, "http-on-stop-request");
window.__ztNet = null;
// The opened sites first, in the order they were opened; then any other tab.
const opened = (window.__ztOpenedTabs || []).filter(t => !t.closing && t.linkedBrowser);
const order = [...opened, ...gBrowser.tabs.filter(t => !opened.includes(t))];
const siteOf = uri => {
  try { return Services.eTLD.getBaseDomain(uri); } catch (e) { try { return uri.host; } catch (e2) { return ""; } }
};
const tabs = order.map(t => {
  const r = net.byTab.get(t.linkedPanel) || {requests: 0, bytes: 0};
  net.byTab.delete(t.linkedPanel);
  const uri = t.linkedBrowser.currentURI;
  return {url: uri.spec, site: siteOf(uri), opened: opened.includes(t), title: t.label,
          requests: r.requests, bytes: r.bytes};
});
let other = {requests: 0, bytes: 0};
for (const r of net.byTab.values()) { other.requests += r.requests; other.bytes += r.bytes; }
other.by_source = Object.fromEntries(net.bySource);
other.top_hosts = [...net.otherHosts].sort((a, b) => b[1] - a[1]).slice(0, 15);
return {requests: net.requests, bytes: net.bytes, tabs, other};
"""


def accept_consent(b, url: str, log) -> str | None:
    """Load a site in the selected tab and accept its cookie banner, looking in the page and
    in its frames (many banners live in an iframe). Returns what was clicked, if anything."""
    try:
        b.m.navigate(url)
    except Exception as exc:  # slow ad-heavy pages can time out; the banner is usually there anyway
        log(f"    {url}: load did not finish ({str(exc)[:80]})")
    clicked = None
    for _ in range(2):  # some banners have a second step
        time.sleep(4)
        b.m.set_context("content")
        b.m.switch_to_frame(None)
        try:
            clicked = b.content(ACCEPT_CONSENT_JS, timeout_ms=15_000) or clicked
        except Exception:
            pass
        try:
            frames = b.content("return window.frames.length;", timeout_ms=10_000) or 0
        except Exception:
            frames = 0
        for i in range(min(frames, 20)):
            try:
                b.m.switch_to_frame(i)
                hit = b.content(ACCEPT_CONSENT_JS, timeout_ms=10_000)
                clicked = hit or clicked
            except Exception:
                pass
            finally:
                try:
                    b.m.switch_to_frame(None)
                except Exception:
                    pass
    log(f"    {url}: {'accepted (' + clicked + ')' if clicked else 'no cookie banner found'}")
    return clicked
