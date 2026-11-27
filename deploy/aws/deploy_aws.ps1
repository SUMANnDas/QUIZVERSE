# Automated AWS Deployment Script for QUIZVERSE (CloudFormation + Docker Compose + HTTPS)
param(
    [Parameter(Mandatory = $true)]
    [string]$GitRepoUrl,

    [Parameter(Mandatory = $true)]
    [string]$AdminPassword,

    [string]$AdminEmail = "admin@quizverse.app",
    [string]$Region = "ap-south-1",
    [string]$StackName = "quizverse-prod",
    [string]$InstanceType = "t3.medium",
    [string]$DomainName = "",
    [string]$KeyName = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

Write-Host "Checking AWS CLI identity..." -ForegroundColor Cyan
aws sts get-caller-identity --region $Region | Out-Null

$Params = @(
    "GitRepoUrl=$GitRepoUrl",
    "AdminEmail=$AdminEmail",
    "AdminPassword=$AdminPassword",
    "InstanceType=$InstanceType"
)
if ($DomainName) { $Params += "DomainName=$DomainName" }
if ($KeyName) { $Params += "KeyName=$KeyName" }

Write-Host "Deploying CloudFormation stack '$StackName' in '$Region'..." -ForegroundColor Cyan
aws cloudformation deploy `
    --region $Region `
    --stack-name $StackName `
    --template-file "$Root\deploy\aws\cloudformation-ec2.yaml" `
    --parameter-overrides $Params `
    --capabilities CAPABILITY_IAM

Write-Host "Fetching live deployment outputs..." -ForegroundColor Green
aws cloudformation describe-stacks `
    --region $Region `
    --stack-name $StackName `
    --query "Stacks[0].Outputs" `
    --output table
