output "instance_public_ip" {
  description = "Public IP of the demo UI instance."
  value       = oci_core_instance.demo.public_ip
}

output "application_url" {
  description = "HTTP URL for the deployed UI. Add TLS before production demos over the internet."
  value       = var.public_base_url != "" ? var.public_base_url : "http://${oci_core_instance.demo.public_ip}"
}

output "compartment_id" {
  description = "Workload compartment OCID."
  value       = local.workload_compartment_id
}

output "dynamic_group_name" {
  description = "Dynamic group created for instance principals."
  value       = var.create_instance_principal_policies ? oci_identity_dynamic_group.instances[0].name : null
}

output "guardrails_policy_enabled" {
  description = "Whether Terraform created the OCI Generative AI policy statement."
  value       = local.enable_generative_ai_policy
}
