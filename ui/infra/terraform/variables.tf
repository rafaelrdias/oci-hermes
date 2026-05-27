variable "tenancy_ocid" {
  description = "Tenancy OCID used for identity resources and availability domain discovery."
  type        = string
}

variable "region" {
  description = "OCI region, for example sa-saopaulo-1."
  type        = string
}

variable "compartment_ocid" {
  description = "Existing workload compartment OCID. Leave empty when create_compartment is true."
  type        = string
  default     = ""
}

variable "create_compartment" {
  description = "Create a new compartment for this workload."
  type        = bool
  default     = false
}

variable "parent_compartment_ocid" {
  description = "Parent compartment OCID for a new compartment. Defaults to tenancy_ocid."
  type        = string
  default     = ""
}

variable "name_prefix" {
  description = "Prefix for OCI resource names."
  type        = string
  default     = "hermes-demo-ui"
}

variable "ssh_public_key" {
  description = "SSH public key allowed on the instance."
  type        = string
  sensitive   = true
}

variable "ssh_allowed_cidr" {
  description = "CIDR allowed to reach SSH. Keep this narrow."
  type        = string
}

variable "allowed_http_cidrs" {
  description = "CIDRs allowed to reach the HTTP reverse proxy."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "allowed_https_cidrs" {
  description = "CIDRs allowed to reach HTTPS when TLS is added."
  type        = list(string)
  default     = []
}

variable "vcn_cidr" {
  description = "VCN CIDR."
  type        = string
  default     = "10.42.0.0/16"
}

variable "subnet_cidr" {
  description = "Public subnet CIDR."
  type        = string
  default     = "10.42.10.0/24"
}

variable "availability_domain_index" {
  description = "Availability domain index to use."
  type        = number
  default     = 0
}

variable "instance_shape" {
  description = "Compute shape."
  type        = string
  default     = "VM.Standard.E4.Flex"
}

variable "shape_ocpus" {
  description = "OCPUs for flexible shapes."
  type        = number
  default     = 1
}

variable "shape_memory_gb" {
  description = "Memory in GB for flexible shapes."
  type        = number
  default     = 8
}

variable "boot_volume_size_gb" {
  description = "Boot volume size in GB."
  type        = number
  default     = 80
}

variable "app_source_mode" {
  description = "Application source mode: none, git, or archive."
  type        = string
  default     = "none"

  validation {
    condition     = contains(["none", "git", "archive"], var.app_source_mode)
    error_message = "app_source_mode must be none, git, or archive."
  }
}

variable "app_repo_url" {
  description = "Git repository URL used when app_source_mode is git."
  type        = string
  default     = ""
}

variable "app_archive_url" {
  description = "Tar.gz archive URL used when app_source_mode is archive."
  type        = string
  default     = ""
}

variable "public_base_url" {
  description = "Public URL exposed to the app."
  type        = string
  default     = ""
}

variable "agent_mode" {
  description = "Runtime agent adapter: mock, http, or command."
  type        = string
  default     = "mock"

  validation {
    condition     = contains(["mock", "http", "command"], var.agent_mode)
    error_message = "agent_mode must be mock, http, or command."
  }
}

variable "agent_http_url" {
  description = "Server-side HTTP endpoint for OpenClaw. Do not include credentials in the URL."
  type        = string
  default     = ""
}

variable "allow_remote_agent_http" {
  description = "Allow the backend to call remote HTTPS OpenClaw endpoints."
  type        = bool
  default     = false
}

variable "guardrails_enabled" {
  description = "Enable OCI Generative AI Guardrails in the deployed backend."
  type        = bool
  default     = true
}

variable "guardrails_mode" {
  description = "Server-side guardrail action: block or monitor."
  type        = string
  default     = "block"

  validation {
    condition     = contains(["block", "monitor"], var.guardrails_mode)
    error_message = "guardrails_mode must be block or monitor."
  }
}

variable "guardrails_stages" {
  description = "Comma-separated stages evaluated by OCI Guardrails: input, output, or both."
  type        = string
  default     = "input,output"
}

variable "guardrails_region" {
  description = "OCI region for Generative AI Guardrails. Defaults to region."
  type        = string
  default     = ""
}

variable "guardrails_service_endpoint" {
  description = "Optional explicit OCI Generative AI Inference endpoint."
  type        = string
  default     = ""
}

variable "guardrails_compartment_ocid" {
  description = "Compartment OCID used by ApplyGuardrails. Defaults to the workload compartment."
  type        = string
  default     = ""
}

variable "guardrails_language_code" {
  description = "Language code sent to OCI Guardrails, for example pt-BR or en."
  type        = string
  default     = "pt-BR"
}

variable "guardrails_fail_closed" {
  description = "Block agent execution if OCI Guardrails cannot be reached."
  type        = bool
  default     = true
}

variable "guardrails_enable_pii" {
  description = "Enable OCI PII detection. OCI PII detection currently supports English text."
  type        = bool
  default     = false
}

variable "create_instance_principal_policies" {
  description = "Create dynamic group and least-privilege policies for the instance."
  type        = bool
  default     = true
}

variable "enable_vault_policy" {
  description = "Allow the instance dynamic group to read OCI Vault secret bundles."
  type        = bool
  default     = true
}

variable "enable_object_storage_policy" {
  description = "Allow the instance dynamic group to read objects in the workload compartment."
  type        = bool
  default     = false
}

variable "enable_generative_ai_policy" {
  description = "Allow the instance dynamic group to use OCI Generative AI resources for Guardrails."
  type        = bool
  default     = true
}

variable "freeform_tags" {
  description = "Freeform tags applied to resources."
  type        = map(string)
  default = {
    managed-by = "terraform"
    workload   = "hermes-demo-ui"
  }
}
