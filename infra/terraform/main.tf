terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "vpc" {
  source = "./modules/vpc"
  name   = var.project_name
  cidr   = var.vpc_cidr
}

module "eks" {
  source     = "./modules/eks"
  name       = var.project_name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
}

module "rds" {
  source     = "./modules/rds"
  name       = var.project_name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
}

module "s3" {
  source = "./modules/s3"
  name   = var.project_name
}

module "msk" {
  source     = "./modules/msk"
  name       = var.project_name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
}

module "elasticache" {
  source     = "./modules/elasticache"
  name       = var.project_name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
}

module "opensearch" {
  source     = "./modules/opensearch"
  name       = var.project_name
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnet_ids
}

module "iam" {
  source     = "./modules/iam"
  name       = var.project_name
  account_id = data.aws_caller_identity.current.account_id
  oidc_arn   = module.eks.oidc_provider_arn
}

data "aws_caller_identity" "current" {}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "rds_endpoint" {
  value = module.rds.endpoint
}

output "s3_buckets" {
  value = module.s3.bucket_names
}
