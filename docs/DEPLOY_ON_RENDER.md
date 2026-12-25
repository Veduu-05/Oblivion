# Put OBLIVION online with Render

Render builds the site from a GitHub repository, so the files go to GitHub first. `render.yaml` then tells Render to create two things: the website and its PostgreSQL database.

Prices and limits below were read on Render's site on 25 December 2026. Check https://render.com/pricing before you pay.

## Before you start

You need:

- a **GitHub** account and GitHub Desktop
- a **Render** account, connected to GitHub
- an **email sending service** that accepts port 2525, such as Brevo. New users can't confirm their address without it. Gmail won't work on Render's free plan, which blocks ports 25, 465 and 587.

From the email service, note the SMTP server, the login, the SMTP key (not your account password) and a sender address that you verified there.

## 1. Put the files on GitHub

1. Unzip `oblivion.zip` into a short folder, such as `C:\dev`.
2. In GitHub Desktop choose **File > Add local repository** and pick the `oblivion` folder, the one with `render.yaml` directly inside.
3. It says this isn't a repository yet. Click **create a repository**, then **Create repository**.
4. Click **Publish repository**. Keep it private if you like; Render can read private ones that you give it access to.
5. On GitHub, open the **Actions** tab and wait for the green tick. This runs the tests, then builds the container and starts it. If something is red, fix that before you go on.

Never put passwords or keys in these files. They belong in Render's settings.

## 2. Create the site on Render

1. The database and website are created in Oregon. For another region, change both `region` lines in `render.yaml` and push. It can't be changed later.
2. In Render choose **New > Blueprint** and connect the repository.
3. Fill in what Render asks for:

| Name | What to enter |
| --- | --- |
| `ADMIN_EMAIL` | Your own address. The account that confirms it becomes the administrator. |
| `SMTP_HOST` | The mail server, for Brevo `smtp-relay.brevo.com` |
| `SMTP_USER` | The SMTP login your mail service shows |
| `SMTP_PASSWORD` | The SMTP key |
| `MAIL_FROM` | `OBLIVION <you@your-domain.com>`, using the verified sender address |

4. Click **Deploy Blueprint**. The first build downloads a lot, so give it time.
5. Open the `https://….onrender.com` address that Render shows on the `oblivion` service.

## 3. First steps on the live site

1. Create an account with the `ADMIN_EMAIL` address and open the link in the email. **Account** now shows the administrator tools.
2. The site starts empty, because sample accounts with a known password would be unsafe online. Create a company account with a second email address, verify the company as administrator, and post the first challenge.
3. Sign up once more as a contributor and send a proposal, to see the whole path working.

## 4. Turn on the AI assistant (optional)

Search and category hints work without any key. For written answers, open the `oblivion` service in Render, go to **Environment**, add `GOOGLE_API_KEY` with your Gemini key and save. Read the notes on Google's free and paid tiers in [FEATURES.md](FEATURES.md#assistant-and-search) first.

## Free or paid

`render.yaml` uses the free plan, so nothing is charged for the two parts. It suits a demo, not real users:

- **The free database stops after 30 days.** Upgrade it within the next 14 days or Render deletes it with everything in it. It has no backups.
- The website sleeps after 15 minutes without visitors. Waking up can take a few minutes, because the free plan has a tenth of a processor.
- The first question to the assistant after a start may fail while its library loads. Ask again.
- Memory is tight: about 370 MB when idle and 475 MB with every feature in use, out of 512 MB, measured on Windows. If it runs out, Render restarts the site.

For real users, change the `plan` lines in `render.yaml` and push:

| Part | Plan | Price a month | Good for |
| --- | --- | --- | --- |
| Website | `0.5c-512mb` | $7 | A small group. Never sleeps, but memory stays tight. |
| Website | `1c-2g` | $25 | Real use |
| Database | `0.1c-256mb` | about $6, plus $0.30 per GB of storage | Starting out. Add `diskSizeGB: 5` under it, or Render reserves 15 GB. |

Upgrade the database before the 30 days are over, and its data stays.

## Your own domain

1. Add the domain on the service's **Settings** page in Render and follow its DNS steps.
2. Under **Environment**, add `WEB_ORIGIN` with the full address, such as `https://oblivion.example`.
3. Turn off the `onrender.com` address on the same **Settings** page. Forms only work on the address in `WEB_ORIGIN`.

## Later changes

Commit and push in GitHub Desktop. Render builds the new version, updates the database structure and switches over. If the new version doesn't start, the old one stays online.

## If something goes wrong

Open the service in Render and read **Logs**.

| What you see | What to do |
| --- | --- |
| `Production needs SMTP_HOST and an https WEB_ORIGIN` | `SMTP_HOST` is empty. Fill it in under **Environment**. |
| `Could not send email` | Check the SMTP login, key and port 2525, and that the `MAIL_FROM` address is verified at your mail service. |
| You confirmed your address but have no administrator tools | `ADMIN_EMAIL` was different or missing. On a paid plan open **Shell** and run `python -m app.make_admin you@example.com`. On the free plan, set `ADMIN_EMAIL` to an address without an account and sign up with it. |
| `Request came from another site.` or forms fail on your own domain | Set `WEB_ORIGIN` to exactly the address in the browser. |
| The service restarts and mentions memory | Use the `1c-2g` plan. |

## Before you invite the public

- Add terms and a privacy notice. The site has neither, and it stores names, email addresses and files.
- Shared files aren't scanned for viruses.
- Pay for the database, so that it has backups.
