output "instance_id" {
  description = "OCI instance OCID."
  value       = oci_core_instance.hermes.id
}

output "public_ip" {
  description = "Public IP assigned to the Hermes worker."
  value       = oci_core_instance.hermes.public_ip
}

output "remote_workdir" {
  description = "Directory used for remote Hermes tasks."
  value       = var.remote_workdir
}

output "ssh_command" {
  description = "SSH command template for the opc user."
  value       = "ssh -i <private-key-file> opc@${oci_core_instance.hermes.public_ip}"
}

output "ssh_config_alias" {
  description = "Suggested local SSH host alias."
  value       = local.ssh_config_alias
}

output "ssh_config_entry" {
  description = "Suggested ~/.ssh/config entry."
  value       = <<-EOT
Host ${local.ssh_config_alias}
  HostName ${oci_core_instance.hermes.public_ip}
  User opc
  IdentityFile <private-key-file>
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UpdateHostKeys no
EOT
}

output "validation_commands" {
  description = "Commands to validate the worker."
  value = [
    "ssh ${local.ssh_config_alias} 'mkdir -p ~/hermes-tasks && pwd'",
    "hermes oci exec --alias ${local.ssh_config_alias} -- 'uname -a'",
    "hermes oci exec --alias ${local.ssh_config_alias} -- 'hermes-worker-ready'",
  ]
}
