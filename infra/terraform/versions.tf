terraform {
  required_version = ">= 1.9"
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 3.6"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 3.3"
    }
  }
  # State kept on the lab VM, outside the Git working tree (it contains secrets in clear text):
  #   terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
  # In a team setting: remote encrypted backend with locking (S3 + DynamoDB, Terraform Cloud...).
  backend "local" {}
}

provider "kubernetes" {
  config_path    = var.kubeconfig
  config_context = var.kube_context
}

provider "helm" {
  kubernetes = {
    config_path    = var.kubeconfig
    config_context = var.kube_context
  }
}
