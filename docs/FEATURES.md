# How the features work

## Proposals

The company accepts, declines or asks for changes; asking needs a message. While it waits, only the contributor can edit the proposal. Sending the new version replaces the old one, puts the proposal back in review and alerts the company, which still sees what it asked for. Earlier versions aren't kept. The company can take the request back, and the contributor can withdraw instead. New versions are refused once the challenge is solved or taken down.

## Workspaces

Accepting a proposal opens a workspace for that challenge at `/workspaces/{id}`, with messages and milestones. It is shared by the company's people and everyone the company accepted for the challenge, so a second accepted contributor sees the earlier messages. Undoing an acceptance removes that person's access and keeps their messages. Site administrators can't open workspaces; they only see a message or file that someone inside reports. A finished workspace is read-only until the company reopens it or accepts someone new.

### Files

People in a workspace can share PDF, PNG, JPG, WebP, Word, Excel, PowerPoint, CSV and TXT files of up to 10 MB, 50 files and 100 MB per workspace. The API checks the name's ending against the content and refuses Office files with macros. It does not scan for viruses. Files are stored in PostgreSQL, so database backups include them. Every download checks access again and is served as a download, never as a page. The person who shared a file and the company can delete it.

## Alerts

The bell in the header counts unread alerts, and `/alerts` lists the latest 50. People are told about new workspace messages and files, new proposals, requested changes and new versions, decisions on their proposals, company verification, challenges an administrator took down and reports. Unread messages from one workspace share one alert, and so do new files. The bell checks every 30 seconds while the tab is visible. Nothing is sent by email.

## Reports and suspension

Signed-in people can report challenges, proposals sent to their company, and messages and files in their workspaces. Every administrator is alerted and decides on `/dashboard`: remove it, suspend its author, mark it as handled or dismiss it. The reporter hears that it was reviewed, and the author isn't told who reported it.

- A report keeps a copy of the text as it was. For files it keeps only the name, so a file deleted before the review can't be opened any more.
- Removing takes a challenge down, blanks a message or deletes a file, and can't be undone. Proposals can't be removed; the company declines them.
- A suspended person is signed out at once and sees the reason when they try to sign in. Their proposals leave the company's list, and a company whose accounts are all suspended has its challenges hidden. Lifting the suspension brings all of it back. Administrators can't be suspended.
- Every decision, and every reported file an administrator opens, is written to `audit_logs`.

Sign-up asks people to confirm that they are 18 or older and stores when they did (`users.adult_confirmed_at`). It is their word, not an age check. Accounts made before this existed have no date and aren't asked.

## Assistant and search

- **Search** mixes keywords with meaning. The model (bge-small-en-v1.5, about 65 MB) downloads once and runs on your machine for free.
- **The assistant** sends the question and the closest passages of a public brief to Google's Gemini. Put a Gemini API key (https://aistudio.google.com/apikey) after `GOOGLE_API_KEY=` in `apps/api/.env` and restart the API (on Render, add it under **Environment**). Without it, pages show matching sentences from the brief.
- Every quote is looked up in the brief before it is shown. Statements whose quotes aren't there are dropped.
- **Free or paid:** on the free tier Google may use what is sent to improve its products, and its terms say not to send personal or confidential information. Those terms also require the paid tier for users in the EEA, Switzerland and the UK, and rule out sites aimed at or likely to be used by people under 18. Read them before launch: https://ai.google.dev/gemini-api/terms
- Each user can ask 20 questions an hour and 50 a day, and `ASSISTANT_DAILY_LIMIT` caps all users together. These counts restart with the API, so on the paid tier also set a budget in Google's billing settings.
- **Category hints** come from invented examples in `app/ai/categories.json`. Replace them with real, labelled challenges when you have some, then run `python -m app.ai.categorize` from `apps/api` to train again.
- After upgrading an existing database, run `alembic upgrade head` and then `python -m app.ai.index` once.
