terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region     = "ap-south-1"
  access_key = var.aws_access_key
  secret_key = var.aws_secret_key
}

# ── S3 Bucket ──────────────────────────
resource "aws_s3_bucket" "cost_optimizer" {
  bucket = "aws-cost-optimizer-reports-preethi-2026"

  tags = {
    Name      = "aws-cost-optimizer"
    ManagedBy = "terraform"
  }
}

# ── Variables ──────────────────────────
variable "aws_access_key" {
  type      = string
  sensitive = true
}

variable "aws_secret_key" {
  type      = string
  sensitive = true
}

# ── Output ─────────────────────────────
output "bucket_name" {
  value = aws_s3_bucket.cost_optimizer.bucket
}