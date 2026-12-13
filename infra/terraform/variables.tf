variable "kubeconfig" {
  description = "Path to the kubeconfig of the k3d cluster"
  type        = string
  default     = "~/.kube/config"
}

variable "kube_context" {
  description = "kubeconfig context of the k3d cluster"
  type        = string
  default     = "k3d-devsecops"
}

variable "environments" {
  # Sizing = sum of container limits + one surge pod for rolling updates:
  #   staging   : app 500m/256Mi x (1 + 1 surge) + db 500m/256Mi  = 1.5 CPU / 768Mi
  #   production: app 500m/256Mi x (2 + 1 surge) + db 500m/256Mi  = 2 CPU   / 1Gi
  description = "Application namespaces and their quotas (limits incl. rolling-update surge)"
  type = map(object({
    cpu    = string
    memory = string
    pods   = number
  }))
  default = {
    staging    = { cpu = "2", memory = "1536Mi", pods = 10 }
    production = { cpu = "3", memory = "2Gi", pods = 10 }
  }
}

variable "kyverno_chart_version" {
  description = "Pinned Kyverno Helm chart version"
  type        = string
  default     = "3.10.0"
}

variable "policy_failure_action" {
  description = "Audit (report only) or Enforce (block) for admission policies"
  type        = string
  default     = "Enforce"
  validation {
    condition     = contains(["Audit", "Enforce"], var.policy_failure_action)
    error_message = "policy_failure_action must be Audit or Enforce."
  }
}

variable "argocd_chart_version" {
  description = "Pinned Argo CD Helm chart version"
  type        = string
  default     = "10.20.9"
}
