# GeroDigest newsletter — deploy via Cloudflare dashboard

1. **KV**: Storage & databases → KV → Create namespace `gerodigest-subs`.
2. **Worker**: Workers & Pages → Create → Start with Hello World → name `gerodigest-news` → Deploy → Edit code → replace everything with `worker.js` → Deploy.
3. **Bindings** (Worker → Settings → Bindings → Add):
   - KV namespace: variable name `SUBS`, namespace `gerodigest-subs`
   - Email / Send email binding: name `EMAIL` (needs domain gerodigest.org onboarded in Email Sending)
4. **Variables** (Settings → Variables and secrets → Add, type Text):
   - `SITE` = `https://gerodigest.org`
   - `API` = `https://news.gerodigest.org`
   - `FROM` = `GeroDigest <digest@gerodigest.org>`
5. **Domain**: Settings → Domains & Routes → Add → Custom domain → `news.gerodigest.org`.
6. **Cron**: Settings → Triggers → Cron Triggers → add `30 9 * * *`, `45 9 * * *`, `0 10 * * *`, `15 10 * * *` (UTC).
7. Test: subscribe on https://gerodigest.org, click the link in the email.
