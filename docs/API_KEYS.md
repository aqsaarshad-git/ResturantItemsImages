# Getting the API keys

The app needs three keys. Put each one in `backend/.env`. That file is never committed to git.
Until a key is added, the step that uses it runs with **mock data**, and the app shows a yellow "Test mode" banner.

| Key | Used for | Cost at 1 menu/day (~30 dishes) |
|---|---|---|
| `GEMINI_API_KEY` | Reading the menu and checking images | Free tier: $0 |
| `BRAVE_API_KEY` | Finding 5 candidate photos per dish | Covered by Brave's $5 monthly credit: $0 |
| `OPENAI_API_KEY` | Generating an image only when no photo fits | About $4/month, at most 10 images/day |

Website layouts change. If a button isn't exactly where described, look for the same words nearby.

---

## 1. Gemini API key (Google AI Studio)

1. Open **https://aistudio.google.com** and sign in with a Google account.
   A company Google account is better than a personal one, so the key belongs to the business.
2. In the left sidebar, click **Get API key**.
3. Click **Create API key**. If it asks for a Google Cloud project, choose **Create API key in new project**.
4. Copy the key. It starts with `AIza…`.
5. Paste it into `backend/.env`:
   ```
   GEMINI_API_KEY=AIza...
   ```

**Billing:** not needed to start, because the free tier covers this volume.
For heavier use, open **Billing** in AI Studio and link a billing account to move to the paid tier.
Note: on the free tier, Google may use your prompts to improve its products. Menus are public information, so this is usually fine.

---

## 2. Brave Search API key

1. Open **https://api-dashboard.search.brave.com** and click **Sign up**. Confirm your email.
2. Go to **Subscriptions** (or **Plans**) and subscribe to the **Search** plan.
   It is usage-based at $5 per 1,000 requests and includes **$5 of free credit every month**, which is about 1,000 searches.
   A credit card is required even though our volume (~900/month) stays inside the credit.
3. If the dashboard offers a **monthly spending limit**, set one (for example $5) so the bill can never surprise you.
4. Go to **API Keys**, click **Add API key**, give it a name such as `menu-images`, and copy it.
5. Paste it into `backend/.env`:
   ```
   BRAVE_API_KEY=BSA...
   ```

---

## 3. OpenAI API key (GPT Image)

1. Open **https://platform.openai.com** and sign up or log in.
   This is the developer platform. A ChatGPT Plus subscription does **not** include API usage.
2. **Add billing:** go to **Settings → Billing → Add payment method**, then add **$5–10 of credit**.
   Under **Limits**, set a monthly budget, for example $10.
3. **Verify the organization if asked:** OpenAI may require it before its image models can be used.
   Go to **Settings → Organization → General → Verify organization** and follow the ID check.
   This can take a few minutes. If generation fails with a "must be verified" error, this step is missing.
4. Go to **API keys** (under **Settings** or the dashboard), click **Create new secret key**, name it `menu-images`, and copy it.
   **The key is shown only once.** It starts with `sk-…`.
5. Paste it into `backend/.env`:
   ```
   OPENAI_API_KEY=sk-...
   ```

---

## 4. Check the keys

From the `backend` folder:

```powershell
.venv\Scripts\python -m scripts.check_keys
```

It confirms each key works and lists the model names your keys can use. No image is generated.
If a configured model shows **NOT FOUND**, copy a name from the list it prints into `.env`
(`GEMINI_READ_MODEL`, `GEMINI_VERIFY_MODEL`, `OPENAI_IMAGE_MODEL`). Then restart the backend.

## Keeping keys safe

- Don't paste keys into chat, email or documents; only into `backend/.env`.
- If a key is ever exposed, delete it on the provider's dashboard and create a new one.
