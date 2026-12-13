# Cluster baseline for the SecureNotes environments:
#   - one namespace per environment, Pod Security Standard "restricted" enforced
#   - resource quotas + default limits, default-deny network policy
#   - Kyverno admission controller + project policies (signed images only)

resource "kubernetes_namespace_v1" "env" {
  for_each = var.environments
  metadata {
    name = each.key
    labels = {
      "pod-security.kubernetes.io/enforce"         = "restricted"
      "pod-security.kubernetes.io/enforce-version" = "latest"
      "pod-security.kubernetes.io/warn"            = "restricted"
      "pod-security.kubernetes.io/audit"           = "restricted"
      "app.kubernetes.io/part-of"                  = "securenotes"
    }
  }
}

resource "kubernetes_resource_quota_v1" "env" {
  for_each = var.environments
  metadata {
    name      = "quota"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }
  spec {
    hard = {
      "limits.cpu"             = each.value.cpu
      "limits.memory"          = each.value.memory
      "pods"                   = each.value.pods
      "services.loadbalancers" = 0
    }
  }
}

resource "kubernetes_limit_range_v1" "env" {
  for_each = var.environments
  metadata {
    name      = "defaults"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }
  spec {
    limit {
      type            = "Container"
      default         = { cpu = "250m", memory = "128Mi" }
      default_request = { cpu = "25m", memory = "64Mi" }
    }
  }
}

resource "kubernetes_network_policy_v1" "default_deny" {
  for_each = var.environments
  metadata {
    name      = "default-deny-all"
    namespace = kubernetes_namespace_v1.env[each.key].metadata[0].name
  }
  spec {
    pod_selector {}
    policy_types = ["Ingress", "Egress"]
  }
}

resource "helm_release" "kyverno" {
  name             = "kyverno"
  namespace        = "kyverno"
  create_namespace = true
  repository       = "https://kyverno.github.io/kyverno/"
  chart            = "kyverno"
  version          = var.kyverno_chart_version
  wait             = true
  timeout          = 600

  # lab sizing (single VM, 4 GB RAM): only the admission controller is needed
  values = [yamlencode({
    admissionController  = { replicas = 1 }
    backgroundController = { enabled = false }
    cleanupController    = { enabled = false }
    reportsController    = { enabled = false }
    features             = { policyExceptions = { enabled = true, namespace = "kyverno" } }
  })]
}

resource "helm_release" "policies" {
  name       = "securenotes-policies"
  namespace  = "kyverno"
  chart      = "${path.module}/../../deploy/policies"
  depends_on = [helm_release.kyverno]

  values = [yamlencode({
    namespaces    = keys(var.environments)
    failureAction = var.policy_failure_action
  })]
}

# ---------------------------------------------------------------- GitOps (production)
resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  version          = var.argocd_chart_version
  wait             = true
  timeout          = 900

  # lab sizing: no SSO (dex), no notifications, no ApplicationSet controller
  values = [yamlencode({
    dex            = { enabled = false }
    notifications  = { enabled = false }
    applicationSet = { replicas = 0 }
    configs = {
      cm     = { "timeout.reconciliation" = "60s", "admin.enabled" = true }
      params = { "server.insecure" = true } # UI reached only through kubectl port-forward on the VM
    }
    server = { service = { type = "ClusterIP" } }
  })]
}

resource "helm_release" "gitops_production" {
  name       = "securenotes-gitops"
  namespace  = "argocd"
  chart      = "${path.module}/../../deploy/argocd"
  depends_on = [helm_release.argocd, kubernetes_namespace_v1.env]
}
