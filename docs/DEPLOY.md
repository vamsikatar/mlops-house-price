# Make it live

You need a GitHub account and a free [Render](https://render.com) account.

## 1. Sign in to GitHub as yourself

The `workflow` permission is needed because this project contains a CI/CD file.

```bash
gh auth login -h github.com -p https -w -s workflow
```

Check that the **active** account is yours:

```bash
gh auth status
```

## 2. Create the repository and push

This makes it public, which keeps CI minutes and image hosting free.

```bash
gh repo create mlops-house-price --public --source=. --push
```

Watch the pipeline from the repository's **Actions** tab. The first run should finish `test`,
`train` and `build`. `deploy` is skipped, because it doesn't know where to deploy yet.

## 3. Let Render download the image

Render needs the image to be public. It may already be: look for a **Public** label under
**Packages > mlops-house-price** on your GitHub profile. If it says Private, open **Package settings >
Change visibility > Public**. GitHub doesn't let you undo this.

## 4. Create the Render service

1. In Render choose **New > Web Service > Existing Image**. Don't pick your repository: the trained
   model isn't in git, so Render's own build would fail, and it would skip the quality gate.
2. Enter the image URL, using your lowercase username and the full commit ID from
   `git rev-parse HEAD`:
   `ghcr.io/<username>/mlops-house-price:<commit>`
3. Pick the **Free** plan. Render preselects a paid one.
4. Under **Advanced**, set the health check path to `/health`.
5. Deploy, then open the `https://….onrender.com` address it gives you.

## 5. Connect the pipeline to Render

Copy the deploy hook from the Render service: **Settings > Deploy > Deploy Hook**. It works like a
password, so store it as a secret. This command asks for it without showing it:

```bash
gh secret set RENDER_DEPLOY_HOOK
```

Then save the public address, replacing the example:

```bash
gh variable set APP_URL --body "https://your-app.onrender.com"
```

Run the pipeline again:

```bash
gh workflow run ci-cd.yml
```

All four jobs should go green. From now on, every push to `main` that passes is live automatically.

## Good to know

- Free Render apps sleep after 15 minutes without visitors. The next visit takes about a minute.
- If the pipeline fails with `denied` while pushing the image, try **Re-run failed jobs** first.
- To roll back, deploy an older image tag from the Render dashboard.
- Keep the repository name once Render is set up. Render only accepts new tags of the same image.

## Run the container on your own computer (optional)

Install Docker Desktop, run `make pipeline`, then:

```bash
docker build -t house-price .
```
```bash
docker run --rm -p 8000:8000 house-price
```
