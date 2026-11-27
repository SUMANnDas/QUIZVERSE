# Automated AWS Deployment Script for QUIZVERSE (CloudFormation + Docker Compose + Caddy HTTPS)
# Supports deploying from a GitHub repo (-GitRepoUrl) OR directly from local git archive via S3.
param(
    [Parameter(Mandatory = $true)]
    [string]$AdminPassword,

    [Parameter(Mandatory = $true)]
    [string]$DomainName,

    [string]$AdminEmail = "suman.mail@travarsa.net",
    [string]$GitRepoUrl = "",
    [string]$Region = "ap-south-1",
    [string]$StackName = "quizverse-prod",
    [string]$InstanceType = "t3.medium",
    [string]$KeyName = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $Root

Write-Host "Checking AWS CLI identity..." -ForegroundColor Cyan
$IdentityJson = aws sts get-caller-identity --region $Region --output json
if ($LASTEXITCODE -ne 0) {
    throw "AWS CLI is not authenticated. Run 'aws login' or 'aws configure' first."
}
$AccountId = ($IdentityJson | ConvertFrom-Json).Account

$Params = @(
    "DomainName=$DomainName",
    "AdminEmail=$AdminEmail",
    "AdminPassword=$AdminPassword",
    "InstanceType=$InstanceType"
)
if ($KeyName) { $Params += "KeyName=$KeyName" }

if ($GitRepoUrl) {
    $Params += "GitRepoUrl=$GitRepoUrl"
} else {
    $Bucket = "quizverse-deploy-$AccountId-$Region"
    $BundleKey = "releases/quizverse-$(Get-Date -Format 'yyyyMMdd-HHmmss').tar.gz"
    $BundlePath = "$env:TEMP\quizverse-bundle.tar.gz"

    Write-Host "Packaging committed repository via git archive..." -ForegroundColor Cyan
    git archive --format=tar.gz -o $BundlePath HEAD

    Write-Host "Ensuring S3 staging bucket s3://$Bucket exists..." -ForegroundColor Cyan
    aws s3api head-bucket --bucket $Bucket --region $Region 2>$null
    if ($LASTEXITCODE -ne 0) {
        if ($Region -eq "us-east-1") {
            aws s3api create-bucket --bucket $Bucket --region $Region | Out-Null
        } else {
            aws s3api create-bucket --bucket $Bucket --region $Region --create-bucket-configuration LocationConstraint=$Region | Out-Null
        }
    }

    Write-Host "Uploading release bundle to s3://$Bucket/$BundleKey ..." -ForegroundColor Cyan
    aws s3 cp $BundlePath "s3://$Bucket/$BundleKey" --region $Region | Out-Null
    Remove-Item $BundlePath -Force -ErrorAction SilentlyContinue

    $Params += "SourceS3Bucket=$Bucket"
    $Params += "SourceS3Key=$BundleKey"
}

Write-Host "Deploying CloudFormation stack '$StackName' in '$Region'..." -ForegroundColor Cyan
aws cloudformation deploy `
    --region $Region `
    --stack-name $StackName `
    --template-file "$Root\deploy\aws\cloudformation-ec2.yaml" `
    --parameter-overrides $Params `
    --capabilities CAPABILITY_IAM

Write-Host ""
Write-Host "Stack provisioned! Point your domain DNS A-record for '$DomainName' to PublicIp below:" -ForegroundColor Green
aws cloudformation describe-stacks `
    --region $Region `
    --stack-name $StackName `
    --query "Stacks[0].Outputs" `
    --output table
