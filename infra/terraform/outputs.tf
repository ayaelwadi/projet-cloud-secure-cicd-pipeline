output "namespaces" {
  description = "Application namespaces created"
  value       = [for ns in kubernetes_namespace_v1.env : ns.metadata[0].name]
}

output "kyverno_version" {
  description = "Deployed Kyverno chart version"
  value       = helm_release.kyverno.version
}

output "argocd_ui" {
  description = "How to reach the Argo CD UI from the VM"
  value       = "kubectl -n argocd port-forward svc/argocd-server 8443:80  (admin password: kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d)"
}
