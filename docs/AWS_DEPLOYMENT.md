# Deploying QUIZVERSE on AWS

QUIZVERSE ships with a complete AWS CloudFormation + Docker Compose + Caddy HTTPS deployment stack under `deploy/aws/`.

## Why HTTPS Is Required on AWS
Modern browsers block `navigator.mediaDevices.getUserMedia` (webcam proctoring) and `Secure` cookies on non-localhost HTTP origins. Using Caddy in `docker-compose.prod.yml` automatically provisions Let's Encrypt TLS certificates for either:
- Your own custom domain (e.g., `https://quiz.yourdomain.com`), OR
- An automatic branded `sslip.io` hostname (`https://quizverse.<EC2_ELASTIC_IP>.sslip.io`) if you do not have a domain yet.

## Prerequisites
1. **Authenticate the AWS CLI** on your machine (and pass `--profile <name>` or set `AWS_PROFILE`):
   ```powershell
   aws login --profile uizverse
   aws sts get-caller-identity --profile uizverse
   ```
2. Check your project's assigned Region (`ap-southeast-2` for the default config) and ensure any EC2 instance type chosen is supported on your AWS plan (e.g., `c7i-flex.large`, `m7i-flex.large`, or `t3.small` on the Free Plan).

## One-Command AWS Deployment

You can deploy either directly from your local repository (auto-packaged via `git archive` and staged in an encrypted private S3 bucket) or from a GitHub URL:

```powershell
# Direct local deployment using sslip.io HTTPS:
.\deploy\aws\deploy_aws.ps1 `
  -AdminEmail "admin@yourdomain.com" `
  -AdminPassword "YourStrongAdminPass!2026" `
  -Region "ap-southeast-2" `
  -Profile "uizverse" `
  -InstanceType "c7i-flex.large"

# Or deploy with a custom domain and GitHub repo:
.\deploy\aws\deploy_aws.ps1 `
  -GitRepoUrl "https://github.com/SUMANnDas/QUIZVERSE.git" `
  -DomainName "quiz.yourdomain.com" `
  -AdminEmail "admin@yourdomain.com" `
  -AdminPassword "YourStrongAdminPass!2026" `
  -Region "ap-southeast-2" `
  -Profile "uizverse"
```

If using a custom domain, add an DNS **A record** pointing `quiz.yourdomain.com` -> `PublicIp`. Caddy will automatically obtain a Let's Encrypt HTTPS certificate on port 443.

### What the Template Provisions
- **EC2 (`c7i-flex.large`, 2 vCPU / 4 GB RAM, 40 GB encrypted GP3 EBS)** running Ubuntu 24.04 + Docker Engine & Compose plugin, with **IMDSv2 enforced** (`HttpPutResponseHopLimit: 1`).
- **Hardened Security Group & SSM Session Manager**: Allows HTTP (`80`) and HTTPS (`443`) only; SSH (`22`) stays disabled unless `-SshAllowedCidr` is explicitly supplied, using `aws ssm start-session` instead.
- **Automated Boot & Seeding**: Reads admin/SMTP parameters securely from AWS Systems Manager Parameter Store (`/quizverse/prod/*`), generates cryptographically random `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `CSRF_SECRET_KEY`, and `CV_SERVICE_API_KEY` values, enables `APP_ENV=production` + `COOKIE_SECURE=true`, starts Caddy + Nginx + FastAPI + OpenCV CV Service + MongoDB 8.0 (`docker-compose.prod.yml`), and seeds the 126-question bank + initial admin account.

## Configuring SMTP Email Verification on EC2
Store your SMTP settings (`smtp-host`, `smtp-port`, `smtp-security`, `smtp-user`, `smtp-password`, `from-email`) in AWS Systems Manager Parameter Store under `/quizverse/prod/*` (`SecureString` for credentials), update `/opt/quizverse/.env`, and recreate `backend`:
```bash
cd /opt/quizverse
sudo docker compose -f docker-compose.prod.yml up -d --force-recreate backend
```

## Optional Managed MongoDB Atlas
To use **MongoDB Atlas** instead of the containerized MongoDB instance, update `MONGODB_URI` in `/opt/quizverse/.env` to your `mongodb+srv://...` connection string and allowlist the EC2 Elastic IP in Atlas Network Access.
