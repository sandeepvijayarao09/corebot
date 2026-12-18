# Deploying Corebot for a team

Out of the box Corebot runs on one Mac for one person, on that person's Claude login.
This guide puts it on a server so everyone at your company can use it, each signed in
as themselves, with their own history and saved facts.

```
 browser ──HTTPS──▶ Cloudflare Access ──tunnel──▶ cloudflared ──▶ corebot ──▶ claude CLI ──▶ Anthropic API
           (company SSO: Google / Okta /    (no open ports      (Python,     (company API key)
            Microsoft; adds the user's       on the server)      SQLite in ./data)
            email as a header)
```

## Before you start

- **A company Anthropic API key.** A personal Claude subscription is for you alone and must
  not serve other people. Create a key at console.anthropic.com under your company's org,
  with billing set up.
- **A domain on Cloudflare** (free plan is fine) and **Cloudflare Zero Trust** (free up to 50 users).
- **One small Linux server** with Docker: 1 vCPU / 2 GB RAM handles a small team.
  Any provider works: an EC2 t3.small, a Lightsail box, a Hetzner VM, or an office machine.

## 1. Create the tunnel and the sign-in rule (Cloudflare dashboard)

1. Zero Trust → Networks → Tunnels → **Create a tunnel** (type: cloudflared). Copy the token.
2. In the tunnel, add a **public hostname**: `corebot.yourcompany.com` → service `http://corebot:8787`.
3. Zero Trust → Access → Applications → **Add a self-hosted application** for
   `corebot.yourcompany.com`. Policy: *Allow* → *Emails ending in* `@yourcompany.com`
   (or your SSO group). Connect your identity provider under Settings → Authentication.

Step 3 is what makes this safe. Corebot trusts the `Cf-Access-Authenticated-User-Email`
header to know who someone is, and only Cloudflare Access sets it. Never expose port 8787
directly, and never put the hostname online without the Access application in front of it.

## 2. Run it on the server

```bash
git clone <your repo> corebot && cd corebot
cp .env.example .env        # fill in the three values
docker compose up -d --build
docker compose logs -f corebot
```

Open `https://corebot.yourcompany.com`. You'll be asked to sign in with company SSO, then
you land in the chat. The voice page is at `/voice`.

## 3. Operate it

| Task | Command |
|---|---|
| Update after a code change | `git pull && docker compose up -d --build` |
| Back up everyone's history, facts and notes | copy `./data/` (`corebot.db` plus the `meetings/` folder) |
| Restart | `docker compose restart corebot` |
| See who's using it | `sqlite3 data/corebot.db "select distinct user_id from facts"` |

## Settings

All of these are environment variables. With none set, Corebot behaves exactly as it does on
your Mac.

| Variable | Local default | Team value | What it does |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | (your login) | company key | Which Anthropic account pays for replies |
| `COREBOT_BIND` | `127.0.0.1` | `0.0.0.0` (set in Dockerfile) | Address the server listens on |
| `COREBOT_HOSTS` | `127.0.0.1,localhost` | `corebot.yourcompany.com` | Hostnames the server answers to; others get 403 |
| `COREBOT_USER_HEADER` | unset (single user) | `Cf-Access-Authenticated-User-Email` | Header that names the signed-in person; requests without it get 401 |
| `COREBOT_HISTORY_CHARS` | `120000` | same, or lower to cut cost | How much recent conversation goes with each reply ([memory.md](memory.md)) |

## Tell your team

- **Voice:** Chrome's online speech service turns speech into text, and replies are spoken by
  the voice each person picks (Google US English by default).
- **Meeting mode** listens to everyone in the room or on speaker. Tell people before you use it.
  Notes are saved on the server in `data/meetings/`.
- **Screen sharing** is off until someone ticks the box. When it's on, a screenshot goes to
  Anthropic with each message. The latest screenshots and attachments are kept on the server in
  `data/uploads/`.
- **Saved data:** chat history, "remember" facts and meeting notes are stored per person in
  plain SQLite on the server. Anyone with server access can read them. More in
  [privacy-and-security.md](privacy-and-security.md).

## Limits

- One server and one SQLite file. That's fine for a team of dozens, but not for a whole large company.
- Each reply starts a `claude` process (2–10 s). People wait only for their own turns, not
  for each other.
- Cost is pay-as-you-go on the API key. Set a monthly spend limit in the Anthropic Console.

## Prefer AWS for sign-in instead of Cloudflare?

Put an Application Load Balancer in front with an **authenticate-oidc** listener rule (your
IdP or Cognito). Run the same container on EC2 or ECS. Set
`COREBOT_USER_HEADER=x-amzn-oidc-identity`. Let only the load balancer's security group reach
port 8787.
