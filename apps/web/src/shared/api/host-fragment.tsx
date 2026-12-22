const capture = `(() => {
  const { pathname, search, hash } = location;
  if (!/^\\/host\\/[^/]+\\/?$/.test(pathname) || !hash) return;
  const key = new URLSearchParams(hash.slice(1)).get("key");
  if (key) window.__voteaxHostKey = { pathname, key };
  history.replaceState(history.state, "", pathname + search);
})();`;

export function HostFragmentScript() {
  // A fixed inline script runs before hydration. It does not contain a key.
  return <script dangerouslySetInnerHTML={{ __html: capture }} />;
}
