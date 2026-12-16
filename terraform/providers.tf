terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }

  # Uncomment and configure for remote S3 + DynamoDB state locking in production:
  # backend "s3" {
  #   bucket         = "your-terraform-state-bucket"
  #   key            = "cloudpulse/eks/terraform.tfstate"
  #   region         = "ap-south-1"
  #   dynamodb_table = "terraform-state-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}
