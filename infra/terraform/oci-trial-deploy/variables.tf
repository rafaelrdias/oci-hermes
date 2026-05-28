variable "region" {
  description = "OCI region used by the provider."
  type        = string
  default     = "us-chicago-1"
}

variable "compartment_ocid" {
  description = "Compartment OCID where the worker will be created."
  type        = string
}

variable "prefix" {
  description = "Name prefix for OCI resources."
  type        = string
  default     = "hermes-worker"
}

variable "ssh_public_key" {
  description = "Public SSH key authorized for opc."
  type        = string

  validation {
    condition     = can(regex("^(ssh-rsa|ssh-ed25519|ecdsa-sha2-[^ ]+|sk-ssh-ed25519@openssh.com|sk-ecdsa-sha2-nistp256@openssh.com) [A-Za-z0-9+/=]+", trimspace(var.ssh_public_key)))
    error_message = "ssh_public_key must be a valid OpenSSH public key."
  }
}

variable "ssh_allowed_cidr" {
  description = "CIDR allowed to access SSH. Prefer your public IP with /32."
  type        = string
  default     = "0.0.0.0/0"
}

variable "ssh_config_alias" {
  description = "Suggested local SSH alias."
  type        = string
  default     = "hermes-oci"
}

variable "remote_workdir" {
  description = "Remote directory used by Hermes task execution."
  type        = string
  default     = "/home/opc/hermes-tasks"
}

variable "vcn_cidr" {
  description = "CIDR block for the VCN."
  type        = string
  default     = "10.20.0.0/16"
}

variable "subnet_cidr" {
  description = "CIDR block for the public subnet."
  type        = string
  default     = "10.20.10.0/24"
}

variable "availability_domain_index" {
  description = "Index of the availability domain returned by OCI."
  type        = number
  default     = 0
}

variable "instance_shape" {
  description = "OCI compute shape."
  type        = string
  default     = "VM.Standard.E5.Flex"
}

variable "instance_ocpus" {
  description = "OCPUs for flexible shapes."
  type        = number
  default     = 2
}

variable "instance_memory_in_gbs" {
  description = "Memory in GB for flexible shapes."
  type        = number
  default     = 16
}

variable "boot_volume_size_gbs" {
  description = "Boot volume size."
  type        = number
  default     = 80
}

variable "oracle_linux_version" {
  description = "Oracle Linux major version used to discover the image."
  type        = string
  default     = "9"
}

variable "image_ocid" {
  description = "Optional custom image OCID."
  type        = string
  default     = ""
}
