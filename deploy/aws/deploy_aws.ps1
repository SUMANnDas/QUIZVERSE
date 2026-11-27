# Automated AWS Deployment Script for QUIZVERSE (CloudFormation + Docker Compose + Caddy HTTPS + SSM Secrets)
# Supports deploying from a GitHub repo (-GitRepoUrl) OR directly from local git archive via encrypted private S3.
param(
    [string]$DomainName = "",
    [string]$AdminEmail = "suman.mail@travarsa.net",
    [string]$AdminPassword = "",
    [string]$GitRepoUrl = "",
    [string]$Region = "ap-southeast-2",
    [string]$Profile = "uizverse",
    [string]$StackName = "quizverse-prod",
    [string]$SsmParamPrefix = "/quizverse/prod",
    [string]$InstanceType = "c7i-flex.large",
    [string]$KeyName = "",
    [string]$SshAllowedCidr = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $Root

$ProfileArgs = @()
if ($Profile) {
    $ProfileArgs = @("--profile", $Profile)
}

Write-Host "Checking AWS CLI identity in region '$Region'..." -ForegroundColor Cyan
$IdentityJson = aws sts get-caller-identity --region $Region @ProfileArgs --output json
if ($LASTEXITCODE -ne 0) {
    throw "AWS CLI is not authenticated. Run 'aws login' first."
}
$AccountId = ($IdentityJson | ConvertFrom-Json).Account

if ($AdminPassword) {
    Write-Host "Storing seed admin credentials in encrypted SSM Parameter Store ($SsmParamPrefix)..." -ForegroundColor Cyan
    aws ssm put-parameter --name "$SsmParamPrefix/seed-admin-password" --type "SecureString" --value $AdminPassword --overwrite --region $Region @ProfileArgs | Out-Null
}
aws ssm put-parameter --name "$SsmParamPrefix/admin-email" --type "String" --value $AdminEmail --overwrite --region $Region @ProfileArgs | Out-Null

$Params = @(
    "DomainName=$DomainName",
    "SsmParamPrefix=$SsmParamPrefix",
    "InstanceType=$InstanceType"
)
if ($KeyName) { $Params += "KeyName=$KeyName" }
if ($SshAllowedCidr) { $Params += "SshAllowedCidr=$SshAllowedCidr" }

if ($GitRepoUrl) {
    $Params += "GitRepoUrl=$GitRepoUrl"
} else {
    $Bucket = "quizverse-deploy-$AccountId-$Region"
    $BundleKey = "releases/quizverse-$(Get-Date -Format 'yyyyMMdd-HHmmss').tar.gz"
    $BundlePath = "$env:TEMP\quizverse-bundle.tar.gz"

    Write-Host "Packaging committed repository via git archive..." -ForegroundColor Cyan
    git archive --format=tar.gz -o $BundlePath HEAD

    Write-Host "Ensuring encrypted private S3 staging bucket s3://$Bucket exists..." -ForegroundColor Cyan
    aws s3api head-bucket --bucket $Bucket --region $Region @ProfileArgs 2>$null
    if ($LASTEXITCODE -ne 0) {
        if ($Region -eq "us-east-1") {
            aws s3api create-bucket --bucket $Bucket --region $Region @ProfileArgs | Out-Null
        } else {
            aws s3api create-bucket --bucket $Bucket --region $Region --create-bucket-configuration LocationConstraint=$Region @ProfileArgs | Out-Null
        }
    }

    aws s3api put-public-access-block --bucket $Bucket --region $Region @ProfileArgs --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true" | Out-Null
    aws s3api put-bucket-encryption --bucket $Bucket --region $Region @ProfileArgs --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}' | Out-Null

    Write-Host "Uploading release bundle to s3://$Bucket/$BundleKey ..." -ForegroundColor Cyan
    aws s3 cp $BundlePath "s3://$Bucket/$BundleKey" --region $Region @ProfileArgs | Out-Null
    Remove-Item $BundlePath -Force -ErrorAction SilentlyContinue

    $Params += "SourceS3Bucket=$Bucket"
    $Params += "SourceS3Key=$BundleKey"
}

Write-Host "Deploying CloudFormation stack '$StackName' in '$Region'..." -ForegroundColor Cyan
aws cloudformation deploy `
    --region $Region @ProfileArgs `
    --stack-name $StackName `
    --template-file "$Root\deploy\aws\cloudformation-ec2.yaml" `
    --parameter-overrides $Params `
    --capabilities CAPABILITY_IAM

Write-Host ""
Write-Host "Stack provisioned! Details:" -ForegroundColor Green
aws cloudformation describe-stacks `
    --region $Region @ProfileArgs `
    --stack-name $StackName `
    --query "Stacks[0].Outputs" `
    --output table
