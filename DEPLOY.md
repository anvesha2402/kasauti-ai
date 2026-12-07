# Deploying Kasauti AI (about 20 minutes, free hosting)

The app runs on **Streamlit Community Cloud** (free) from a **GitHub** repository and calls an AI model:
**Google Gemini** (free tier) or **Claude** (paid). You need a GitHub account, a Streamlit Community Cloud
account and one AI key.

---

## Step 1. Get a free AI key (5 min)

**Option A: Google Gemini (free, recommended for the competition)**

1. Go to **aistudio.google.com** and sign in with a Gmail account.
2. Click **Get API key** → **Create API key**.
3. Name it `kasauti-rtc`, keep **Default Gemini Project** selected, click **Create key**.
4. Copy the key (starts with `AIza`). Keep it private: never paste it into GitHub, the deck or a chat.

The free tier allows only a few requests per minute and a daily cap. Single checks are instant; a
batch or benchmark run goes slower because the app waits and retries when it hits the limit (the
20-claim holdout benchmark takes a few minutes). Google may use free-tier prompts to improve its
products, so do not paste confidential client copy.

**Option B: Claude (paid, about USD 0.03-0.05 per check)**

1. Go to **console.anthropic.com**, add about USD 5 credit in **Billing**, set a spend limit in **Limits**.
2. **API Keys** → **Create Key** → copy it (starts with `sk-ant-`).

If both keys are set, the app uses Claude.

## Step 2. Put the code on GitHub (5 min)

1. Sign in at **github.com** → top-right **+** → **New repository**.
2. Name it `kasauti-ai`. Public or Private both work. Click **Create repository**.
3. On the new repo page click **uploading an existing file**.
4. Unzip `kasauti-ai.zip` on your laptop, open the `kasauti-ai` folder, select **everything inside it**
   (including the `.streamlit` folder; on Mac press Cmd+Shift+. to show hidden folders) and drag it into the browser.
5. Click **Commit changes**.
6. Check that `app.py` and `requirements.txt` sit at the top level of the repo (not inside another folder).

Do **not** upload a `secrets.toml` file. Only `secrets.toml.example` belongs in the repo.

## Step 3. Deploy on Streamlit Community Cloud (5 min)

1. Go to **share.streamlit.io** and **Continue with GitHub**. Allow access to your repositories.
2. Click **Create app** → **Deploy a public app from GitHub** (or "Yup, I have an app").
3. Fill in:
   - Repository: `<your-username>/kasauti-ai`
   - Branch: `main`
   - Main file path: `app.py`
   - App URL: pick something like `kasauti-ai` (you get `https://kasauti-ai.streamlit.app`)
4. Click **Advanced settings**:
   - Python version: **3.12**
   - Secrets: paste
     ```toml
     GEMINI_API_KEY = "AIza...your key..."
     ```
     (or, for Claude: `ANTHROPIC_API_KEY = "sk-ant-..."`)
5. Click **Deploy**. The first build takes 2-4 minutes.

## Step 4. Check it works (3 min)

1. The sidebar should show **🟢 AI + rules · Gemini · gemini-flash-latest** (or Claude). If it shows 🟡 Rules only, the key is
   missing: open the app → **⋮ (bottom right) → Settings → Secrets**, fix it, save.
2. Pick a sample claim → **Check claim**. You should see a verdict, score, tests, evidence and a rewrite.
3. Open **Benchmark** → **Holdout set** → **AI + rules** → **Run benchmark**. Note the accuracy and
   "Risky claims caught" for the deck and poster (the rule engine alone scored 7/20 and caught 4/12).
   Download the CSV as proof.

## Step 5. Before the presentation

- **Wake the app.** Free apps go to sleep when nobody visits for a while. Open the link 10 minutes before
  you present; if you see "This app has gone to sleep", click the button to wake it.
- **Put the link on the poster** as a QR code (any free QR generator → paste the `.streamlit.app` URL).
- **Backup plan.** Record a 60-second screen video of a check, and keep the app running on a laptop
  (`streamlit run app.py`, see README). With no internet or key, the app still works in rules-only mode.
- **Demo script (90 s):** paste "Earth-friendly bamboo toothbrush" → Risky + rewrite; paste
  "Jaivik Bharat certified organic toor dal (NPOP)" with evidence "NPOP certificate" → Verified;
  show Benchmark results; show the audit log download.

## Updating the app

Edit a file on GitHub (pencil icon → Commit). Streamlit redeploys automatically within a minute.

## After the competition

Delete or rotate the API key in the Anthropic Console, and reboot or delete the app in Streamlit if
you do not want it public.

## Troubleshooting

| Problem | Fix |
|---|---|
| "ModuleNotFoundError" in the build log | `requirements.txt` is not at the repo root. Move it next to `app.py`. |
| Sidebar says Rules only | Secrets missing or misspelt. The name must be exactly `GEMINI_API_KEY` (or `ANTHROPIC_API_KEY`). |
| "AI layer unavailable (ClientError)" with Gemini | Key wrong, or the daily free limit is used up. Wait until tomorrow or make a key with another Gmail. |
| Gemini model not found | Add `KASAUTI_GEMINI_MODEL = "gemini-2.5-flash"` (or any model listed in AI Studio) to Secrets. |
| Note says "AI layer unavailable (AuthenticationError)" | Key is wrong or was deleted. Create a new one. |
| "AI layer unavailable (RateLimitError)" or billing error | Add credit in the Console, or wait a minute. |
| Fonts look plain | The page loads Montserrat and Open Sans from Google Fonts; a blocked network shows the fallback font. |
