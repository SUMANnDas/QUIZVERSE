# Deploying QUIZVERSE on AWS

QUIZVERSE ships with a complete AWS CloudFormation + Docker Compose + Caddy HTTPS deployment stack under `deploy/aws/`.

## Why HTTPS Is Required on AWS
Modern browsers block `navigator.mediaDevices.getUserMedia` (webcam proctoring) and `Secure` cookies on non-localhost HTTP origins. Using Caddy in `docker-compose.prod.yml` automatically provisions Let's Encrypt TLS certificates for either:
- Your own custom domain (e.g., `https://exam.yourdomain.com`), OR
- An automatic `sslip.io` hostname (`https://<EC2_ELASTIC_IP>.sslip.io`) if you do not have a domain yet.

## Prerequisites
1. **Push your repository to GitHub** (`main` branch).
2. **Authenticate the AWS CLI** on your machine:
   ```powershell
   aws login
   # or: aws configure
   aws sts get-caller-identity
   ```
3. *(Optional)* Create an EC2 Key Pair in your target region if you want SSH access.

## One-Command AWS Deployment (ap-south-1)

You can deploy either directly from your local repository (auto-packaged via `git archive` and staged in S3) or from a GitHub URL:

```powershell
# Direct local deployment (no GitHub URL required):
.\deploy\aws\deploy_aws.ps1 `
  -DomainName "quiz.yourdomain.com" `
  -AdminEmail "suman.mail@travarsa.net" `
  -AdminPassword "YourStrongAdminPass!2026" `
  -Region "ap-south-1" `
  -InstanceType "t3.medium"

# Or deploy from GitHub:
.\deploy\aws\deploy_aws.ps1 `
  -GitRepoUrl "https://github.com/SUMANnDas/QUIZVERSE.git" `
  -DomainName "quiz.yourdomain.com" `
  -AdminEmail "suman.mail@travarsa.net" `
  -AdminPassword "YourStrongAdminPass!2026" `
  -Region "ap-south-1"
```

After CloudFormation prints `PublicIp`, add an **A record** in your DNS provider pointing `quiz.yourdomain.com` -> `PublicIp`. Caddy will automatically obtain a Let's Encrypt HTTPS certificate on port 443.

### What the Template Provisions
- **EC2 (`t3.medium`, 4 GB RAM, 30 GB encrypted GP3 EBS)** running Ubuntu 24.04 + Docker Engine & Compose plugin.
- **Elastic IP + Security Group** allowing HTTP (`80`), HTTPS (`443`), and optional SSH (`22`).
- **Automated Boot & Seeding**: Clones the repository to `/opt/quizverse`, generates cryptographically random `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CSRF_SECRET_KEY`, and `CV_SERVICE_API_KEY` values, enables `APP_ENV=production` + `COOKIE_SECURE=true`, starts Caddy + Nginx + FastAPI + OpenCV CV Service + MongoDB 8.0 (`docker-compose.prod.yml`), and seeds the 126-question bank + initial admin account.

## Updating SMTP Credentials on EC2
After SSHing into `/opt/quizverse`, update `EMAIL_TRANSPORT=smtp` and your `SMTP_*` variables in `/opt/quizverse/.env` and restart the backend:
```bash
cd /opt/quizverse
sudo docker compose -f docker-compose.prod.yml up -d backend
```

## Optional Managed MongoDB Atlas
To use **MongoDB Atlas** instead of the containerized MongoDB instance, update `MONGODB_URI` in `/opt/quizverse/.env` to your `mongodb+srv://...` connection string and allowlist the EC2 Elastic IP in Atlas Network Access.
