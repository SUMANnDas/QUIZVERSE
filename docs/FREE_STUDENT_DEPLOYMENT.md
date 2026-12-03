# Free Student Deployment Guide ($0/month, No Credit Card)

Because AWS credits expire and EC2/EBS/Elastic IP billing starts automatically afterward, you can run the complete **QUIZVERSE** platform for **$0/month permanently** without adding a credit card using:

1. **Frontend**: **Vercel Hobby (Free)** (`https://<your-app>.vercel.app`) — Global CDN, automatic HTTPS, SPA routing, `Permissions-Policy` camera/mic headers (`frontend/vercel.json`).
2. **Backend + Computer Vision + WebSockets**: **Hugging Face Spaces Docker (Free CPU Basic: 2 vCPU, 16 GB RAM)** *or* **Render Free Web Service (`render.yaml`, 750 free hours/month)**.
   - Why not put OpenCV/MediaPipe directly in Vercel Serverless Functions? Measured Python CV packages (`cv2`, `mediapipe`, `scipy`, `numpy`, `matplotlib`) exceed 400 MB uncompressed, Vercel Functions have a 300s Hobby WebSocket max duration, and in-memory rate limits/CV temporal trackers do not persist across stateless serverless invocations.
3. **Database**: **MongoDB Atlas M0 Sandbox (`512 MB`, `$0/month` forever, no credit card)**.

*(If you have a student `.edu`/college email, you can also claim the [GitHub Student Developer Pack](https://education.github.com/pack) for additional free cloud/domain credits.)*

---

## Step 1: Create Free MongoDB Atlas M0 Database
1. Sign up at [MongoDB Atlas](https://www.mongodb.com/atlas) (no credit card required).
2. Create an **M0 Free** cluster and a database user (`quizverse_user` + strong password).
3. Under **Network Access**, add `0.0.0.0/0` so Render / Hugging Face Spaces can connect.
4. Copy the connection string:
   ```text
   mongodb+srv://quizverse_user:<PASSWORD>@cluster0.xxxxx.mongodb.net/quizverse?retryWrites=true&w=majority
   ```

---

## Step 2: Deploy Backend + Embedded CV (Choose Render or Hugging Face Spaces)

### Option A: Render Free (`render.yaml` Blueprint)
1. Push your repo to GitHub and sign in at [Render](https://render.com) with GitHub (**no credit card required**).
2. Click **New → Blueprint**, select your `QUIZVERSE` repository (`render.yaml` auto-configures the Docker build and auto-generates 32+ char secrets).
3. Fill in:
   - `MONGODB_URI`: your Atlas `mongodb+srv://...` connection string
   - `FRONTEND_URL`: `https://<your-vercel-app>.vercel.app`
   - `CORS_ORIGINS`: `https://<your-vercel-app>.vercel.app`
   - Optional `SMTP_*` variables (`EMAIL_TRANSPORT=smtp`) or leave `EMAIL_TRANSPORT=local_outbox` for demo/dev verification tokens.
4. Once live (`https://quizverse-api.onrender.com/health`), Render free services sleep after 15 minutes of inactivity and wake in ~30–60s on first hit.

### Option B: Hugging Face Spaces Free Docker (16 GB RAM, 48h sleep timeout)
1. Create a free account at [Hugging Face](https://huggingface.co) and create a new **Docker Space** (`CPU basic · 2 vCPU · 16 GB · FREE`).
2. Copy the repo contents + set Space Dockerfile or copy `deploy/free/Dockerfile.hf` to `Dockerfile` at Space root, exposing port `7860`.
3. Add **Variables & Secrets** in Space Settings (`APP_ENV=production`, `COOKIE_SECURE=true`, `COOKIE_SAMESITE=lax`, `CV_SERVICE_MODE=embedded`, `MONGODB_URI`, `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CSRF_SECRET_KEY`, `CV_SERVICE_API_KEY`, `FRONTEND_URL`, `CORS_ORIGINS`, `CORS_ORIGIN_REGEX=^https://.*\.vercel\.app$`).

*(Note: Backend startup automatically creates all 16 MongoDB collections, indexes, 16 exam templates, and 273 verified questions.)*

---

## Step 3: Deploy Frontend on Vercel Free
1. Update [`frontend/vercel.json`](../../frontend/vercel.json) so `/api/(.*)` and `/health` point to your Render or Hugging Face Space HTTPS URL (`https://<your-backend>/api/$1`), OR set `VITE_API_BASE_URL` cleanly in Vercel Project Environment Variables.
2. In **Vercel** (`Root Directory: frontend`, `Framework Preset: Vite`):
   - Set `VITE_WS_BASE_URL=wss://<your-backend-host>/api/v1` (so live proctoring WebSockets connect directly to your Docker backend while REST `/api/*` uses first-party Vercel rewrites!).
   - Deploy (`npx vercel --prod` from `frontend/` or push to GitHub).

---

## Step 4: Turn Off AWS EC2 Cleanly Before Credits Expire
Once your free Vercel + Render/HF + Atlas deployment is verified:
```powershell
# Remove the AWS CloudFormation stack (deletes EC2 instance, Elastic IP, EBS volume, security groups)
aws cloudformation delete-stack --stack-name quizverse-prod --region ap-southeast-2 --profile uizverse
```
Always check **EC2 → Instances / Volumes / Elastic IPs** in the AWS Console to ensure `0` running instances and `0` unattached Elastic IPs remain.
