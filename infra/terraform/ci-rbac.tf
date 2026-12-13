# Identity used by the self-hosted CI runner (least privilege):
#   - may deploy into "staging" only (built-in "edit" role: no RBAC changes)
#   - may read / refresh the production Argo CD Application, but has NO rights in "production":
#     production changes only through Git (GitOps).

resource "kubernetes_service_account_v1" "ci_deployer" {
  metadata {
    name      = "ci-deployer"
    namespace = kubernetes_namespace_v1.env["staging"].metadata[0].name
  }
  automount_service_account_token = false
}

resource "kubernetes_secret_v1" "ci_deployer_token" {
  metadata {
    name      = "ci-deployer-token"
    namespace = kubernetes_service_account_v1.ci_deployer.metadata[0].namespace
    annotations = {
      "kubernetes.io/service-account.name" = kubernetes_service_account_v1.ci_deployer.metadata[0].name
    }
  }
  type                           = "kubernetes.io/service-account-token"
  wait_for_service_account_token = true
}

resource "kubernetes_role_binding_v1" "ci_deployer_staging" {
  metadata {
    name      = "ci-deployer-edit"
    namespace = kubernetes_namespace_v1.env["staging"].metadata[0].name
  }
  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "ClusterRole"
    name      = "edit"
  }
  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account_v1.ci_deployer.metadata[0].name
    namespace = kubernetes_service_account_v1.ci_deployer.metadata[0].namespace
  }
}

resource "kubernetes_role_v1" "ci_argocd_observer" {
  metadata {
    name      = "ci-argocd-observer"
    namespace = helm_release.argocd.namespace
  }
  rule {
    api_groups     = ["argoproj.io"]
    resources      = ["applications"]
    resource_names = ["securenotes-production"]
    verbs          = ["get", "patch"] # patch = refresh annotation only (sync source stays Git)
  }
}

resource "kubernetes_role_binding_v1" "ci_argocd_observer" {
  metadata {
    name      = "ci-argocd-observer"
    namespace = helm_release.argocd.namespace
  }
  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "Role"
    name      = kubernetes_role_v1.ci_argocd_observer.metadata[0].name
  }
  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account_v1.ci_deployer.metadata[0].name
    namespace = kubernetes_service_account_v1.ci_deployer.metadata[0].namespace
  }
}
