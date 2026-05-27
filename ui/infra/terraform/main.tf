locals {
  parent_compartment_id       = var.parent_compartment_ocid != "" ? var.parent_compartment_ocid : var.tenancy_ocid
  workload_compartment_id     = var.create_compartment ? oci_identity_compartment.workload[0].id : var.compartment_ocid
  guardrails_compartment_id   = var.guardrails_compartment_ocid != "" ? var.guardrails_compartment_ocid : local.workload_compartment_id
  guardrails_region           = var.guardrails_region != "" ? var.guardrails_region : var.region
  enable_generative_ai_policy = var.enable_generative_ai_policy || var.guardrails_enabled
  dns_label                   = substr(replace(var.name_prefix, "-", ""), 0, 15)
  cloud_init_public_url       = var.public_base_url != "" ? var.public_base_url : "http://localhost"

  ingress_rules = concat(
    flatten([
      for cidr in var.allowed_http_cidrs : [
        {
          cidr = cidr
          port = 80
        }
      ]
    ]),
    flatten([
      for cidr in var.allowed_https_cidrs : [
        {
          cidr = cidr
          port = 443
        }
      ]
    ])
  )

  dynamic_group_name = "${var.name_prefix}-instances"
  instance_policy_statements = concat(
    var.enable_vault_policy ? [
      "Allow dynamic-group ${local.dynamic_group_name} to read secret-bundles in compartment id ${local.workload_compartment_id}",
      "Allow dynamic-group ${local.dynamic_group_name} to read vaults in compartment id ${local.workload_compartment_id}"
    ] : [],
    var.enable_object_storage_policy ? [
      "Allow dynamic-group ${local.dynamic_group_name} to read objects in compartment id ${local.workload_compartment_id}",
      "Allow dynamic-group ${local.dynamic_group_name} to read buckets in compartment id ${local.workload_compartment_id}"
    ] : [],
    local.enable_generative_ai_policy ? [
      "Allow dynamic-group ${local.dynamic_group_name} to use generative-ai-family in compartment id ${local.guardrails_compartment_id}"
    ] : []
  )
}

resource "oci_identity_compartment" "workload" {
  count          = var.create_compartment ? 1 : 0
  compartment_id = local.parent_compartment_id
  name           = var.name_prefix
  description    = "Compartment for the AI agent demo UI workload."
  enable_delete  = false
  freeform_tags  = var.freeform_tags
}

data "oci_identity_availability_domains" "ads" {
  compartment_id = var.tenancy_ocid
}

data "oci_core_images" "ol9" {
  compartment_id           = local.workload_compartment_id
  operating_system         = "Oracle Linux"
  operating_system_version = "9"
  shape                    = var.instance_shape
  sort_by                  = "TIMECREATED"
  sort_order               = "DESC"
}

resource "oci_core_vcn" "demo" {
  compartment_id = local.workload_compartment_id
  cidr_block     = var.vcn_cidr
  display_name   = "${var.name_prefix}-vcn"
  dns_label      = local.dns_label
  freeform_tags  = var.freeform_tags
}

resource "oci_core_internet_gateway" "demo" {
  compartment_id = local.workload_compartment_id
  vcn_id         = oci_core_vcn.demo.id
  display_name   = "${var.name_prefix}-igw"
  enabled        = true
  freeform_tags  = var.freeform_tags
}

resource "oci_core_route_table" "public" {
  compartment_id = local.workload_compartment_id
  vcn_id         = oci_core_vcn.demo.id
  display_name   = "${var.name_prefix}-public-rt"
  freeform_tags  = var.freeform_tags

  route_rules {
    destination       = "0.0.0.0/0"
    destination_type  = "CIDR_BLOCK"
    network_entity_id = oci_core_internet_gateway.demo.id
  }
}

resource "oci_core_security_list" "public" {
  compartment_id = local.workload_compartment_id
  vcn_id         = oci_core_vcn.demo.id
  display_name   = "${var.name_prefix}-public-sl"
  freeform_tags  = var.freeform_tags

  egress_security_rules {
    destination = "0.0.0.0/0"
    protocol    = "all"
  }

  ingress_security_rules {
    protocol = "6"
    source   = var.ssh_allowed_cidr

    tcp_options {
      min = 22
      max = 22
    }
  }

  dynamic "ingress_security_rules" {
    for_each = local.ingress_rules
    content {
      protocol = "6"
      source   = ingress_security_rules.value.cidr

      tcp_options {
        min = ingress_security_rules.value.port
        max = ingress_security_rules.value.port
      }
    }
  }
}

resource "oci_core_subnet" "public" {
  compartment_id             = local.workload_compartment_id
  vcn_id                     = oci_core_vcn.demo.id
  cidr_block                 = var.subnet_cidr
  display_name               = "${var.name_prefix}-public-subnet"
  dns_label                  = "public"
  route_table_id             = oci_core_route_table.public.id
  security_list_ids          = [oci_core_security_list.public.id]
  prohibit_public_ip_on_vnic = false
  freeform_tags              = var.freeform_tags
}

resource "oci_core_instance" "demo" {
  compartment_id      = local.workload_compartment_id
  availability_domain = data.oci_identity_availability_domains.ads.availability_domains[var.availability_domain_index].name
  display_name        = "${var.name_prefix}-ol9"
  shape               = var.instance_shape
  freeform_tags       = var.freeform_tags

  shape_config {
    ocpus         = var.shape_ocpus
    memory_in_gbs = var.shape_memory_gb
  }

  create_vnic_details {
    subnet_id        = oci_core_subnet.public.id
    assign_public_ip = true
    hostname_label   = "demo"
  }

  source_details {
    source_type             = "image"
    source_id               = data.oci_core_images.ol9.images[0].id
    boot_volume_size_in_gbs = var.boot_volume_size_gb
  }

  metadata = {
    ssh_authorized_keys = var.ssh_public_key
    user_data = base64encode(templatefile("${path.module}/cloud-init.yaml.tftpl", {
      app_source_mode         = var.app_source_mode
      app_repo_url            = var.app_repo_url
      app_archive_url         = var.app_archive_url
      public_base_url         = local.cloud_init_public_url
      agent_mode              = var.agent_mode
      agent_http_url          = var.agent_http_url
      allow_remote_agent_http = tostring(var.allow_remote_agent_http)
      guardrails_enabled      = tostring(var.guardrails_enabled)
      guardrails_mode         = var.guardrails_mode
      guardrails_stages       = var.guardrails_stages
      guardrails_region       = local.guardrails_region
      guardrails_endpoint     = var.guardrails_service_endpoint
      guardrails_compartment  = local.guardrails_compartment_id
      guardrails_language     = var.guardrails_language_code
      guardrails_fail_closed  = tostring(var.guardrails_fail_closed)
      guardrails_enable_pii   = tostring(var.guardrails_enable_pii)
    }))
  }
}

resource "oci_identity_dynamic_group" "instances" {
  count          = var.create_instance_principal_policies ? 1 : 0
  compartment_id = var.tenancy_ocid
  name           = local.dynamic_group_name
  description    = "Instances allowed to access supporting services for ${var.name_prefix}."
  matching_rule  = "ALL {instance.compartment.id = '${local.workload_compartment_id}'}"
  freeform_tags  = var.freeform_tags
}

resource "oci_identity_policy" "instance_principal" {
  count          = var.create_instance_principal_policies && length(local.instance_policy_statements) > 0 ? 1 : 0
  compartment_id = var.tenancy_ocid
  name           = "${var.name_prefix}-instance-principal"
  description    = "Least-privilege instance-principal policy for ${var.name_prefix}."
  statements     = local.instance_policy_statements
  freeform_tags  = var.freeform_tags

  depends_on = [oci_identity_dynamic_group.instances]
}
